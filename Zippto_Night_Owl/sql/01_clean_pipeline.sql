-- =============================================================================
-- Zippto Night Owl | 01_clean_pipeline.sql (M1: Data Quality & Transformation)
-- Engine: DuckDB SQL
-- Purpose: Transform raw messy order data into clean, IST-normalized, deduplicated
--          analytics tables with linked refunds, cost allocation, and audit logs.
-- =============================================================================

-- 1. Raw ingestion view (assumes CSVs loaded into raw_* tables by src/etl.py)
--    raw_orders, raw_customers, raw_stores, raw_riders, raw_experiment, raw_cost_rider

-- 2. Standardize city names, parse UTC vs IST timestamps, and flag issues
CREATE OR REPLACE TABLE stg_orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city AS city_raw,
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'mum'       THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'ggn'       THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        WHEN 'hyderbad'  THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city,
    created_at AS created_at_raw,
    source_system,
    -- Identify UTC directly from raw timestamp markers (Z, +00:00, UTC, GMT),
    -- NOT solely by assuming every legacy_pos row is UTC.
    regexp_matches(TRIM(created_at), '(Z|\\+00:00|UTC|GMT)$') AS is_utc,
    -- Convert UTC wall clock to IST wall clock (+05:30 = +330 min); preserve raw IST otherwise.
    CASE
        WHEN regexp_matches(TRIM(created_at), 'Z$')
            THEN CAST(strptime(REPLACE(TRIM(created_at), 'Z', ''), '%Y-%m-%dT%H:%M:%S') AS TIMESTAMP) + INTERVAL '330' MINUTE
        WHEN regexp_matches(TRIM(created_at), '\\+00:00$')
            THEN CAST(strptime(REPLACE(TRIM(created_at), '+00:00', ''), '%Y-%m-%dT%H:%M:%S') AS TIMESTAMP) + INTERVAL '330' MINUTE
        WHEN regexp_matches(TRIM(created_at), '(UTC|GMT)$')
            THEN CAST(strptime(TRIM(regexp_replace(TRIM(created_at), '(UTC|GMT)$', '')), '%Y-%m-%d %H:%M:%S') AS TIMESTAMP) + INTERVAL '330' MINUTE
        ELSE CAST(TRIM(created_at) AS TIMESTAMP)
    END AS created_at_ist,
    -- Keep naive raw hour solely for Trap-Toggle / Data Quality audit comparisons
    EXTRACT(HOUR FROM CASE
        WHEN regexp_matches(TRIM(created_at), 'T')
            THEN CAST(strptime(regexp_replace(TRIM(created_at), '(Z|\\+00:00)$', ''), '%Y-%m-%dT%H:%M:%S') AS TIMESTAMP)
        ELSE CAST(TRIM(regexp_replace(TRIM(created_at), '(UTC|GMT)$', '')) AS TIMESTAMP)
    END)::INT AS hour_raw,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test
FROM raw_orders;

-- 3. Remove QA test orders FIRST, then deduplicate on canonical order_id
--    Note: Total duplicate order_id rows in raw = 3,702 (3,685 non-test + 17 test).
--    Naive exact-row dedup only catches 1,133 rows because 2,569 pairs differ
--    across source_system (UTC vs IST format) or city spelling!
CREATE OR REPLACE TABLE clean_orders_all_statuses AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at_ist
        ) AS rn
    FROM stg_orders
    WHERE NOT is_test
)
WHERE rn = 1;

-- 4. Aggregate refunds by stripping the '-R' suffix to link back to parent DELIVERED order
--    (Refund rows are stamped EXACTLY +6 hours after the parent delivered order!)
CREATE OR REPLACE TABLE clean_refunds AS
SELECT
    REGEXP_REPLACE(order_id, '-R$', '') AS parent_order_id,
    COUNT(*)                            AS refund_row_count,
    SUM(gmv)                            AS refund_gmv,       -- negative value
    SUM(-gmv)                           AS refund_abs,       -- positive magnitude
    MIN(created_at_ist)                 AS refunded_at_ist
FROM clean_orders_all_statuses
WHERE status = 'REFUNDED'
GROUP BY 1;

-- 5. Build the explicit Store-Night Spine (16 night-enabled stores x 56 nights = 896 store-nights)
--    Using CROSS JOIN + GENERATE_SERIES ensures even zero-order store-nights are charged Rs 2,300!
CREATE OR REPLACE TABLE store_night_spine AS
WITH nights AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM GENERATE_SERIES(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
),
night_stores AS (
    SELECT store_id, city
    FROM raw_stores
    WHERE night_enabled = TRUE
),
night_order_counts AS (
    SELECT
        store_id,
        CAST(created_at_ist AS DATE) AS night_date,
        COUNT(*) AS sn_orders
    FROM clean_orders_all_statuses
    WHERE status = 'DELIVERED'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3
    GROUP BY 1, 2
)
SELECT
    ns.store_id,
    ns.city,
    n.night_date,
    COALESCE(noc.sn_orders, 0) AS sn_orders,
    2300.0 AS fixed_store_night_cost,
    CASE WHEN COALESCE(noc.sn_orders, 0) > 0
         THEN 2300.0 / noc.sn_orders
         ELSE NULL
    END AS allocated_store_cost_per_order
FROM night_stores ns
CROSS JOIN nights n
LEFT JOIN night_order_counts noc
    ON ns.store_id = noc.store_id AND n.night_date = noc.night_date;

-- 6. Final analytical fact table: cleaned DELIVERED orders enriched with refunds, costs,
--    experiment group, store flag, time dimensions, and contribution margin.
CREATE OR REPLACE TABLE fact_delivered_orders AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.city_raw,
    o.source_system,
    o.is_utc,
    o.created_at_ist,
    CAST(o.created_at_ist AS DATE) AS order_date_ist,
    EXTRACT(HOUR FROM o.created_at_ist)::INT AS hour_ist,
    o.hour_raw,
    (EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3) AS is_night,
    CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3
         THEN 'Night' ELSE 'Day'
    END AS daypart,
    CASE
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3   THEN '00-03 Night'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 6 AND 11  THEN '06-11 Morning'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 12 AND 16 THEN '12-16 Afternoon'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 17 AND 21 THEN '17-21 Evening Peak'
        ELSE '22-23 Late Eve'
    END AS hour_band,
    (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch,
    (FLOOR(DATEDIFF('day', DATE '2026-08-03', CAST(o.created_at_ist AS DATE)) / 7) + 1)::INT AS week_num,
    DATE_TRUNC('week', o.created_at_ist)::DATE AS week_start,
    EXTRACT(ISODOW FROM o.created_at_ist)::INT AS dow_iso,
    o.gmv,
    o.discount,
    o.delivery_fee,
    COALESCE(o.promo_code, 'NONE') AS promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    (o.delivered_minutes <= o.promised_minutes) AS on_time,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    COALESCE(r.refund_abs, 0.0) AS refund_abs,
    (r.parent_order_id IS NOT NULL) AS is_refunded,
    o.gmv + COALESCE(r.refund_gmv, 0.0) AS net_gmv,
    s.night_enabled,
    e.experiment_group,
    c.signup_date,
    rc.rider_cost_per_order,
    7.0 AS packaging_cost,
    -- Strict cost_sheet.json formula: Net revenue = 22% of (GMV - discount) + delivery fee
    0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee) - rc.rider_cost_per_order - 7.0 AS cm_before_store,
    CASE
        WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
             AND EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3
        THEN COALESCE(sn.allocated_store_cost_per_order, 0.0)
        ELSE 0.0
    END AS allocated_store_cost,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee) - rc.rider_cost_per_order - 7.0
        - CASE
            WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
                 AND EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3
            THEN COALESCE(sn.allocated_store_cost_per_order, 0.0)
            ELSE 0.0
          END AS cm_order,
    -- Alternative sensitivity: refund claws back 22% GM
    (0.22 * (o.gmv + COALESCE(r.refund_gmv, 0.0) - o.discount) + o.delivery_fee) - rc.rider_cost_per_order - 7.0
        - CASE
            WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
                 AND EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3
            THEN COALESCE(sn.allocated_store_cost_per_order, 0.0)
            ELSE 0.0
          END AS cm_order_ref_gm_adj,
    -- Severe sensitivity: Zippto absorbs 100% of refunded GMV
    (0.22 * (o.gmv - o.discount) + o.delivery_fee - COALESCE(r.refund_abs, 0.0)) - rc.rider_cost_per_order - 7.0
        - CASE
            WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
                 AND EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3
            THEN COALESCE(sn.allocated_store_cost_per_order, 0.0)
            ELSE 0.0
          END AS cm_order_full_ref_loss
FROM clean_orders_all_statuses o
LEFT JOIN clean_refunds r ON o.order_id = r.parent_order_id
LEFT JOIN raw_stores s ON o.store_id = s.store_id
LEFT JOIN raw_experiment e ON o.customer_id = e.customer_id
LEFT JOIN raw_customers c ON o.customer_id = c.customer_id
LEFT JOIN raw_cost_rider rc ON EXTRACT(HOUR FROM o.created_at_ist)::INT = rc.hour
LEFT JOIN store_night_spine sn
    ON o.store_id = sn.store_id
    AND CAST(o.created_at_ist AS DATE) = sn.night_date
WHERE o.status = 'DELIVERED';
