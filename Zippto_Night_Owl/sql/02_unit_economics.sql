-- =============================================================================
-- Zippto Night Owl | 02_unit_economics.sql (M2: Contribution Margin Analysis)
-- =============================================================================

-- 1. Contribution Margin Waterfall by Hour Band (Since Launch)
--    Explicitly pulls total fixed night store cost from store_night_spine so even
--    zero-order store-nights are included in the 00-03 Night band.
WITH spine_total AS (
    SELECT SUM(fixed_store_night_cost) AS total_night_store_cost
    FROM store_night_spine
)
SELECT
    f.hour_band,
    COUNT(*)                                       AS orders,
    ROUND(AVG(f.gmv), 2)                           AS avg_gmv,
    ROUND(AVG(f.discount), 2)                      AS avg_discount,
    ROUND(AVG(f.delivery_fee), 2)                  AS avg_delivery_fee,
    ROUND(AVG(f.net_revenue), 2)                   AS avg_net_revenue,
    ROUND(AVG(f.rider_cost_per_order), 2)          AS avg_rider_cost,
    ROUND(AVG(f.packaging_cost), 2)                AS avg_packaging_cost,
    ROUND(CASE WHEN f.hour_band = '00-03 Night' THEN MAX(s.total_night_store_cost) / COUNT(*) ELSE 0.0 END, 2) AS avg_store_fixed_cost,
    ROUND(
        (SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
         - CASE WHEN f.hour_band = '00-03 Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END)
        / COUNT(*),
    2) AS cm_per_order,
    ROUND(
        SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
        - CASE WHEN f.hour_band = '00-03 Night' THEN MAX(s.total_night_store_cost) ELSE 0.0 END,
    2) AS total_cm,
    ROUND(AVG(CASE WHEN f.on_time THEN 100.0 ELSE 0.0 END), 2) AS on_time_pct,
    ROUND(SUM(f.refund_abs) / SUM(f.gmv) * 100.0, 2)           AS refund_rate_pct
FROM fact_delivered_orders f
CROSS JOIN spine_total s
WHERE f.since_launch
GROUP BY f.hour_band
ORDER BY f.hour_band;

-- 2. Contribution Margin by City x Daypart (Since Launch)
--    Uses city-level fixed costs directly from store_night_spine (all 896 store-nights).
WITH city_spine AS (
    SELECT city, SUM(fixed_store_night_cost) AS city_fixed_cost
    FROM store_night_spine
    GROUP BY city
)
SELECT
    f.city,
    f.daypart,
    COUNT(*)                                       AS orders,
    ROUND(AVG(f.gmv), 2)                           AS avg_gmv,
    ROUND(AVG(f.net_revenue), 2)                   AS avg_net_revenue,
    ROUND(AVG(f.rider_cost_per_order), 2)          AS avg_rider_cost,
    ROUND(CASE WHEN f.daypart = 'Night' THEN MAX(cs.city_fixed_cost) / COUNT(*) ELSE 0.0 END, 2) AS avg_store_cost,
    ROUND(AVG(f.cm_before_store), 2)               AS var_cm_per_order,
    ROUND(
        (SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
         - CASE WHEN f.daypart = 'Night' THEN MAX(cs.city_fixed_cost) ELSE 0.0 END)
        / COUNT(*),
    2) AS cm_per_order,
    ROUND(
        SUM(f.net_revenue) - SUM(f.rider_cost_per_order) - SUM(f.packaging_cost)
        - CASE WHEN f.daypart = 'Night' THEN MAX(cs.city_fixed_cost) ELSE 0.0 END,
    2) AS total_cm
FROM fact_delivered_orders f
JOIN city_spine cs ON f.city = cs.city
WHERE f.since_launch
GROUP BY f.city, f.daypart
ORDER BY f.city, f.daypart;

-- 3. Night Unit Economics by City x Experiment Group (Reveals Subsidy Effect!)
SELECT
    city,
    experiment_group,
    COUNT(*)                                       AS orders,
    ROUND(AVG(gmv), 2)                             AS avg_gmv,
    ROUND(AVG(delivery_fee), 2)                    AS avg_fee,
    ROUND(AVG(cm_before_store), 2)                 AS var_cm_per_order,
    ROUND(AVG(allocated_store_cost), 2)            AS avg_store_cost,
    ROUND(AVG(cm_order), 2)                        AS cm_per_order,
    ROUND(SUM(cm_order), 2)                        AS total_cm
FROM fact_delivered_orders
WHERE since_launch AND is_night
GROUP BY city, experiment_group
ORDER BY city, experiment_group;

-- 4. Store-Level Night Drill-Down (All 16 Night-Enabled Stores)
SELECT
    f.city,
    f.store_id,
    COUNT(*)                                       AS night_orders,
    ROUND(COUNT(*) / 56.0, 2)                      AS orders_per_store_night,
    ROUND(AVG(f.gmv), 2)                           AS avg_gmv,
    ROUND(AVG(f.cm_before_store), 2)               AS var_cm_per_order,
    ROUND(AVG(f.allocated_store_cost), 2)          AS avg_store_cost,
    ROUND(AVG(f.cm_order), 2)                      AS cm_per_order,
    ROUND(SUM(f.cm_order), 2)                      AS total_cm,
    ROUND(2300.0 / NULLIF(AVG(f.cm_before_store), 0), 1) AS breakeven_orders_per_night
FROM fact_delivered_orders f
WHERE f.since_launch AND f.is_night
GROUP BY f.city, f.store_id
ORDER BY cm_per_order ASC;

-- 5. Zero-Order Store-Nights Audit Check
SELECT
    COUNT(*)                                       AS total_store_nights,
    SUM(CASE WHEN sn_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
    SUM(fixed_store_night_cost)                    AS total_fixed_store_cost
FROM store_night_spine;
