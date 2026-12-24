-- =============================================================================
-- Zippto Night Owl | 04_experiment_readout.sql (M4: A/B Test & Novelty Effect)
-- =============================================================================

-- 1. User-level experiment mart (all 42,000 assigned customers)
CREATE OR REPLACE TABLE exp_user_mart AS
WITH pre AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv,
        SUM(cm_before_store) AS pre_cm
    FROM fact_delivered_orders
    WHERE NOT since_launch
    GROUP BY customer_id
),
post_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(net_gmv) AS night_net_gmv,
        SUM(cm_before_store) AS night_cm_var,
        SUM(cm_order) AS night_cm_full,
        SUM(delivery_fee) AS night_delivery_fee,
        SUM(discount) AS night_discount
    FROM fact_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY customer_id
),
post_day AS (
    SELECT
        customer_id,
        COUNT(*) AS day_orders,
        SUM(gmv) AS day_gmv,
        SUM(cm_before_store) AS day_cm
    FROM fact_delivered_orders
    WHERE since_launch AND NOT is_night
    GROUP BY customer_id
)
SELECT
    e.customer_id,
    e.experiment_group,
    e.assigned_at,
    c.city,
    c.signup_date,
    COALESCE(p.pre_orders, 0)         AS pre_orders,
    COALESCE(p.pre_gmv, 0.0)          AS pre_gmv,
    COALESCE(p.pre_cm, 0.0)           AS pre_cm,
    COALESCE(n.night_orders, 0)       AS night_orders,
    CASE WHEN COALESCE(n.night_orders, 0) >= 1 THEN 1 ELSE 0 END AS night_converted,
    CASE WHEN COALESCE(n.night_orders, 0) >= 2 THEN 1 ELSE 0 END AS night_repeat,
    COALESCE(n.night_gmv, 0.0)        AS night_gmv,
    COALESCE(n.night_net_gmv, 0.0)    AS night_net_gmv,
    COALESCE(n.night_cm_var, 0.0)     AS night_cm_var,
    COALESCE(n.night_cm_full, 0.0)    AS night_cm_full,
    COALESCE(d.day_orders, 0)         AS day_orders,
    COALESCE(d.day_gmv, 0.0)          AS day_gmv,
    COALESCE(d.day_cm, 0.0)           AS day_cm,
    COALESCE(n.night_orders, 0) + COALESCE(d.day_orders, 0) AS total_post_orders,
    COALESCE(n.night_cm_var, 0.0) + COALESCE(d.day_cm, 0.0) AS total_post_cm_var,
    COALESCE(n.night_cm_full, 0.0) + COALESCE(d.day_cm, 0.0) AS total_post_cm_full
FROM raw_experiment e
JOIN raw_customers c ON e.customer_id = c.customer_id
LEFT JOIN pre p ON e.customer_id = p.customer_id
LEFT JOIN post_night n ON e.customer_id = n.customer_id
LEFT JOIN post_day d ON e.customer_id = d.customer_id;

-- 2. Weekly novelty effect tracker (Weeks 9 to 16)
SELECT
    f.week_num,
    f.week_start,
    SUM(CASE WHEN f.experiment_group = 'control' THEN 1 ELSE 0 END)       AS ctrl_orders,
    SUM(CASE WHEN f.experiment_group = 'free_delivery' THEN 1 ELSE 0 END) AS free_orders,
    ROUND(SUM(CASE WHEN f.experiment_group = 'control' THEN 1 ELSE 0 END) * 1.0
          / (SELECT COUNT(*) FROM raw_experiment WHERE experiment_group = 'control'), 5) AS ctrl_opu,
    ROUND(SUM(CASE WHEN f.experiment_group = 'free_delivery' THEN 1 ELSE 0 END) * 1.0
          / (SELECT COUNT(*) FROM raw_experiment WHERE experiment_group = 'free_delivery'), 5) AS free_opu,
    ROUND(
        (SUM(CASE WHEN f.experiment_group = 'free_delivery' THEN 1 ELSE 0 END) * 1.0
         / (SELECT COUNT(*) FROM raw_experiment WHERE experiment_group = 'free_delivery')
         / NULLIF(SUM(CASE WHEN f.experiment_group = 'control' THEN 1 ELSE 0 END) * 1.0
         / (SELECT COUNT(*) FROM raw_experiment WHERE experiment_group = 'control'), 0) - 1) * 100.0,
    2) AS lift_pct
FROM fact_delivered_orders f
WHERE f.since_launch AND f.is_night
GROUP BY f.week_num, f.week_start
ORDER BY f.week_num;

-- 3. Night customer cohort retention (First night week -> subsequent weeks)
WITH first_wk AS (
    SELECT customer_id, experiment_group, MIN(week_num) AS cohort_wk
    FROM fact_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY customer_id, experiment_group
)
SELECT
    fw.cohort_wk,
    f.week_num - fw.cohort_wk AS wk_offset,
    COUNT(DISTINCT f.customer_id) AS active_customers
FROM fact_delivered_orders f
JOIN first_wk fw ON f.customer_id = fw.customer_id
WHERE f.since_launch AND f.is_night
GROUP BY fw.cohort_wk, f.week_num - fw.cohort_wk
ORDER BY fw.cohort_wk, wk_offset;
