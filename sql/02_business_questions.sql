-- =============================================================================
-- 02_business_questions.sql
-- Zippto Night Owl - All 12 Mandatory Business Questions (Executable DuckDB SQL)
-- =============================================================================
-- Each query below is executed directly against tables built by 01_data_cleaning.sql.
-- Night  = 00:00 <= IST hour < 04:00
-- Launch = 2026-09-28 00:00:00 IST (Week 9 Monday)
-- =============================================================================

-- Q1: How many delivered orders remain after cleaning across all 16 weeks?
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks
FROM orders_clean;

-- Q2: Net GMV (GMV minus refunded GMV) by city since launch, ranked highest to lowest.
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr
FROM orders_clean
WHERE is_post_launch
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: Percentage of delivered orders since launch that are night orders.
SELECT
    COUNT(*) FILTER (WHERE is_night) AS night_orders,
    COUNT(*) AS total_post_launch_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS night_order_share_pct
FROM orders_clean
WHERE is_post_launch;

-- Q4: Average order value (AOV = Total GMV / Delivered order count) for night and day since launch.
SELECT
    period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(SUM(gmv) / COUNT(*), 2) AS aov_inr
FROM orders_clean
WHERE is_post_launch
GROUP BY period
ORDER BY period DESC;

-- Q5: On-time delivery percentage (delivered_minutes <= promised_minutes) for night and day since launch.
SELECT
    period,
    COUNT(*) AS delivered_orders,
    COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 2) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM orders_clean
WHERE is_post_launch
GROUP BY period
ORDER BY period DESC;

-- Q6: Contribution margin per order for night and day since launch (including ALL night store-nights).
WITH store_night_costs AS (
    SELECT SUM(night_store_fixed_cost) AS total_night_store_cost
    FROM night_store_spine
)
SELECT
    o.period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(o.net_revenue) / COUNT(*), 2) AS avg_net_revenue_inr,
    ROUND(SUM(o.rider_cost) / COUNT(*), 2) AS avg_rider_cost_inr,
    ROUND(SUM(o.packaging_cost) / COUNT(*), 2) AS avg_packaging_cost_inr,
    ROUND(
        CASE WHEN o.period = 'Night' THEN snc.total_night_store_cost / COUNT(*) ELSE 0.0 END,
        2
    ) AS avg_night_store_cost_inr,
    ROUND(
        (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost)
         - CASE WHEN o.period = 'Night' THEN snc.total_night_store_cost ELSE 0.0 END) / COUNT(*),
        2
    ) AS contribution_margin_per_order_inr,
    ROUND(
        (SUM(o.net_revenue_pre_refund) - SUM(o.rider_cost) - SUM(o.packaging_cost)
         - CASE WHEN o.period = 'Night' THEN snc.total_night_store_cost ELSE 0.0 END) / COUNT(*),
        2
    ) AS cm_per_order_pre_refund_inr
FROM orders_clean o
CROSS JOIN store_night_costs snc
WHERE o.is_post_launch
GROUP BY o.period, snc.total_night_store_cost
ORDER BY o.period DESC;

-- Q7: City with the most negative contribution margin per night order since launch.
WITH city_store_cost AS (
    SELECT city, SUM(night_store_fixed_cost) AS city_night_store_cost
    FROM night_store_spine
    GROUP BY city
)
SELECT
    o.city,
    COUNT(*) AS night_orders,
    ROUND(SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - csc.city_night_store_cost, 2) AS total_night_cm_inr,
    ROUND(
        (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - csc.city_night_store_cost) / COUNT(*),
        2
    ) AS cm_per_night_order_inr
FROM orders_clean o
JOIN city_store_cost csc ON o.city = csc.city
WHERE o.is_post_launch AND o.is_night
GROUP BY o.city, csc.city_night_store_cost
ORDER BY cm_per_night_order_inr ASC;

-- Q8: Night repeat rate (% of night customers with >= 2 night orders since launch).
WITH customer_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders_clean
    WHERE is_post_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    COUNT(*) FILTER (WHERE night_order_count >= 2) AS repeat_night_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_order_count >= 2) / COUNT(*), 2) AS night_repeat_rate_pct
FROM customer_night_orders;

-- Q9: Refund rate (Refunded GMV / GMV * 100) for night and day since launch.
SELECT
    period,
    COUNT(*) AS delivered_orders,
    COUNT(*) FILTER (WHERE is_refunded) AS refunded_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_gmv_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_refunded) / COUNT(*), 2) AS refund_rate_order_pct
FROM orders_clean
WHERE is_post_launch
GROUP BY period
ORDER BY period DESC;

-- Q10: Number of duplicate order rows removed (total across raw orders, plus breakdown).
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM stg_orders;

-- Q11: Number of raw rows containing UTC timestamps.
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (WHERE is_utc_source) AS utc_timestamp_rows,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_utc_source) / COUNT(*), 2) AS utc_share_pct
FROM stg_orders;

-- Q12: Experiment performance: night orders per assigned user (all 42,000 assigned users in denominator).
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(COUNT(o.order_id), 0) AS night_orders
    FROM dim_experiment e
    LEFT JOIN orders_clean o
        ON e.customer_id = o.customer_id
       AND o.is_post_launch
       AND o.is_night
    GROUP BY e.customer_id, e.experiment_group
),
summary AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        COUNT(*) FILTER (WHERE night_orders >= 1) AS converted_users,
        SUM(night_orders) AS total_night_orders,
        1.0 * SUM(night_orders) / COUNT(*) AS night_orders_per_user,
        100.0 * COUNT(*) FILTER (WHERE night_orders >= 1) / COUNT(*) AS conversion_rate_pct
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    s.*,
    ROUND(
        100.0 * (
            (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'free_delivery')
            - (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'control')
        ) / (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'control'),
        2
    ) AS frequency_lift_pct
FROM summary s
ORDER BY experiment_group DESC;
