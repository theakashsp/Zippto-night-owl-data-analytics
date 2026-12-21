-- =============================================================================
-- 04_experiment_analysis.sql
-- Zippto Night Owl - A/B Experiment SQL Tables (Customer-Level Randomization)
-- =============================================================================

-- 1. Randomization balance check (city distribution + signup tenure + pre-launch activity)
WITH pre_launch_activity AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_launch_orders,
        SUM(gmv) AS pre_launch_gmv
    FROM orders_clean
    WHERE NOT is_post_launch
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    COUNT(*) FILTER (WHERE c.city = 'Bengaluru') AS bengaluru_users,
    COUNT(*) FILTER (WHERE c.city = 'Mumbai') AS mumbai_users,
    COUNT(*) FILTER (WHERE c.city = 'Gurugram') AS gurugram_users,
    COUNT(*) FILTER (WHERE c.city = 'Hyderabad') AS hyderabad_users,
    ROUND(AVG(date_diff('day', c.signup_date, DATE '2026-09-28')), 2) AS avg_tenure_days,
    ROUND(AVG(COALESCE(p.pre_launch_orders, 0)), 4) AS avg_pre_launch_orders,
    ROUND(AVG(COALESCE(p.pre_launch_gmv, 0.0)), 2) AS avg_pre_launch_gmv
FROM dim_experiment e
JOIN dim_customers c ON e.customer_id = c.customer_id
LEFT JOIN pre_launch_activity p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- 2. Customer-level night outcome table (denominator = ALL 42,000 assigned users)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    COUNT(*) FILTER (WHERE COALESCE(n.night_orders, 0) >= 1) AS converted_users,
    ROUND(100.0 * COUNT(*) FILTER (WHERE COALESCE(n.night_orders, 0) >= 1) / COUNT(*), 4) AS conversion_rate_pct,
    SUM(COALESCE(n.night_orders, 0)) AS total_night_orders,
    ROUND(1.0 * SUM(COALESCE(n.night_orders, 0)) / COUNT(*), 4) AS night_orders_per_user,
    ROUND(SUM(COALESCE(n.night_gmv, 0.0)) / NULLIF(SUM(COALESCE(n.night_orders, 0)), 0), 2) AS night_aov_inr,
    ROUND(SUM(COALESCE(n.night_fee, 0.0)) / NULLIF(SUM(COALESCE(n.night_orders, 0)), 0), 2) AS avg_delivery_fee_inr,
    ROUND(SUM(COALESCE(n.night_cm, 0.0)) / NULLIF(SUM(COALESCE(n.night_orders, 0)), 0), 2) AS night_cm_per_order_inr,
    ROUND(SUM(COALESCE(n.night_cm, 0.0)) / COUNT(*), 2) AS night_cm_per_assigned_user_inr
FROM dim_experiment e
LEFT JOIN (
    SELECT
        customer_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS night_gmv,
        SUM(delivery_fee) AS night_fee,
        SUM(contribution_margin) AS night_cm
    FROM orders_clean
    WHERE is_post_launch AND is_night
    GROUP BY customer_id
) n ON e.customer_id = n.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- 3. Weekly novelty analysis across Weeks 9-16
WITH weeks AS (
    SELECT UNNEST([9, 10, 11, 12, 13, 14, 15, 16]) AS week_num
),
group_sizes AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment
    GROUP BY experiment_group
),
weekly_orders AS (
    SELECT
        week_num,
        experiment_group,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT customer_id) AS converted_users
    FROM orders_clean
    WHERE is_post_launch AND is_night
    GROUP BY week_num, experiment_group
)
SELECT
    w.week_num,
    g.experiment_group,
    g.assigned_users,
    COALESCE(wo.night_orders, 0) AS night_orders,
    COALESCE(wo.converted_users, 0) AS converted_users,
    ROUND(1.0 * COALESCE(wo.night_orders, 0) / g.assigned_users, 5) AS night_orders_per_user,
    ROUND(100.0 * COALESCE(wo.converted_users, 0) / g.assigned_users, 4) AS conversion_rate_pct
FROM weeks w
CROSS JOIN group_sizes g
LEFT JOIN weekly_orders wo
    ON w.week_num = wo.week_num
   AND g.experiment_group = wo.experiment_group
ORDER BY w.week_num, g.experiment_group DESC;
