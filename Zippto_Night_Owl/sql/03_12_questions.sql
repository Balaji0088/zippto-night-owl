-- =============================================================================
-- Zippto Night Owl | 03_12_questions.sql (M3: Exact Queries for Q1 through Q12)
-- =============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders_16w
FROM fact_delivered_orders;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*)                                 AS delivered_orders,
    ROUND(SUM(gmv), 2)                       AS gross_gmv,
    ROUND(SUM(refund_abs), 2)                AS refunds,
    ROUND(SUM(net_gmv), 2)                   AS net_gmv
FROM fact_delivered_orders
WHERE since_launch
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%).
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*)                                  AS total_orders,
    ROUND(SUM(CASE WHEN is_night THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS night_share_pct
FROM fact_delivered_orders
WHERE since_launch;

-- Q4: Average order value (GMV) of night orders and day orders since launch.
SELECT
    daypart,
    COUNT(*)           AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv
FROM fact_delivered_orders
WHERE since_launch
GROUP BY daypart
ORDER BY daypart;

-- Q5: On-time % (delivered within promised minutes) for night and day since launch.
SELECT
    daypart,
    SUM(CASE WHEN on_time THEN 1 ELSE 0 END) AS on_time_orders,
    COUNT(*)                                 AS total_orders,
    ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0.0 END), 4) AS on_time_pct
FROM fact_delivered_orders
WHERE since_launch
GROUP BY daypart
ORDER BY daypart;

-- Q6: Contribution margin per order for night and day since launch
--     (includes fixed night store cost across all 896 store-nights via store_night_spine).
WITH store_cost_total AS (
    SELECT SUM(fixed_store_night_cost) AS total_night_store_cost
    FROM store_night_spine
)
SELECT
    f.daypart,
    COUNT(*) AS orders,
    ROUND(SUM(f.net_revenue), 2) AS total_net_revenue,
    ROUND(SUM(f.rider_cost_per_order), 2) AS total_rider_cost,
    ROUND(SUM(f.packaging_cost), 2) AS total_packaging_cost,
    ROUND(CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END, 2) AS total_night_store_cost,
    ROUND(
        (SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
         - CASE WHEN f.daypart = 'Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END)
        / COUNT(*),
    2) AS contribution_margin_per_order
FROM fact_delivered_orders f
CROSS JOIN store_cost_total s
WHERE f.since_launch
GROUP BY f.daypart
ORDER BY f.daypart;

-- Q7: Which city has the most negative contribution margin per night order?
WITH city_store_cost AS (
    SELECT city, SUM(fixed_store_night_cost) AS city_fixed_cost
    FROM store_night_spine
    GROUP BY city
)
SELECT
    f.city,
    COUNT(*) AS night_orders,
    ROUND(
        (SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(c.city_fixed_cost))
        / COUNT(*),
    2) AS cm_per_night_order,
    ROUND(SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost) - MAX(c.city_fixed_cost), 2) AS total_night_cm
FROM fact_delivered_orders f
JOIN city_store_cost c ON f.city = c.city
WHERE f.since_launch AND f.is_night
GROUP BY f.city
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (% of night customers with >= 2 night orders since launch).
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM fact_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    COUNT(*)                                           AS total_night_customers,
    ROUND(SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch.
SELECT
    daypart,
    ROUND(SUM(refund_abs), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2)        AS gross_gmv,
    ROUND(SUM(refund_abs) * 100.0 / SUM(gmv), 4) AS refund_rate_pct
FROM fact_delivered_orders
WHERE since_launch
GROUP BY daypart
ORDER BY daypart;

-- Q10: How many duplicate order rows did you remove?
SELECT
    (SELECT COUNT(*) FROM stg_orders)
    - (SELECT COUNT(DISTINCT order_id) FROM stg_orders) AS total_raw_duplicate_rows,
    (SELECT COUNT(*) FROM stg_orders WHERE NOT is_test)
    - (SELECT COUNT(DISTINCT order_id) FROM stg_orders WHERE NOT is_test) AS non_test_duplicate_rows_removed,
    (SELECT COUNT(*) FROM stg_orders WHERE is_test)
    - (SELECT COUNT(DISTINCT order_id) FROM stg_orders WHERE is_test) AS test_duplicate_rows;

-- Q11: How many raw rows have timestamps stamped in UTC?
--      Identified directly from raw timestamp markers (Z, +00:00, UTC, GMT)
--      AND reconciled against source_system = 'legacy_pos'.
SELECT
    SUM(CASE WHEN regexp_matches(TRIM(created_at), '(Z|\\+00:00|UTC|GMT)$') THEN 1 ELSE 0 END) AS raw_utc_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS legacy_pos_rows,
    SUM(CASE WHEN regexp_matches(TRIM(created_at), '(Z|\\+00:00|UTC|GMT)$') != (source_system = 'legacy_pos') THEN 1 ELSE 0 END) AS discrepancy_rows
FROM raw_orders;

-- Q12: Experiment — night orders per assigned user (free_delivery vs control) and % lift.
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM raw_experiment
    GROUP BY experiment_group
),
night_ord AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM fact_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY experiment_group
),
rates AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        n.night_orders,
        n.night_orders * 1.0 / a.assigned_users AS orders_per_user
    FROM assigned a
    JOIN night_ord n ON a.experiment_group = n.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(orders_per_user, 6) AS night_orders_per_user,
    ROUND(
        (MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_user END) OVER ()
         - MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END) OVER ())
        * 100.0 / MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END) OVER (),
    4) AS lift_pct_over_control
FROM rates
ORDER BY experiment_group;
