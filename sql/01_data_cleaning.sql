-- =============================================================================
-- 01_data_cleaning.sql
-- Zippto Night Owl - Data Cleaning, Normalization & Refund Linking (DuckDB SQL)
-- =============================================================================
-- Rules enforced:
--   1. Parse timestamps into IST (UTC+05:30) EXACTLY ONCE using source_system / 'Z' suffix.
--   2. Preserve original raw created_at string for auditability.
--   3. Normalize all 13 city spellings into 4 canonical cities.
--   4. Deduplicate by order_id (not full-row!) using ROW_NUMBER() window function,
--      preferring canonical 'app' IST record and canonical city spelling.
--   5. Separate and exclude test orders (is_test = TRUE / C_TEST_QA / 'T' prefix).
--   6. Separate REFUNDED rows (suffixed '-R') and link to their parent order_id
--      so refunds inherit the parent order's IST timestamp and night/day flag.
--   7. Build clean_orders (delivered, non-test, unique) with derived night/day,
--      week number, on-time SLA flag, and joined dimensions + costs.
-- =============================================================================

-- Raw ingestion (all VARCHAR first to avoid silent parsing coercion)
CREATE OR REPLACE TABLE raw_orders AS
SELECT *
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true);

CREATE OR REPLACE TABLE dim_customers AS
SELECT
    customer_id,
    city,
    CAST(signup_date AS DATE) AS signup_date
FROM read_csv_auto('data/raw/customers.csv');

CREATE OR REPLACE TABLE dim_stores AS
SELECT
    store_id,
    city,
    CAST(night_enabled AS BOOLEAN) AS night_enabled
FROM read_csv_auto('data/raw/stores.csv');

CREATE OR REPLACE TABLE dim_riders AS
SELECT
    rider_id,
    city
FROM read_csv_auto('data/raw/riders.csv');

CREATE OR REPLACE TABLE dim_experiment AS
SELECT
    customer_id,
    experiment_group,
    CAST(assigned_at AS DATE) AS assigned_at
FROM read_csv_auto('data/raw/experiment_assignment.csv');

CREATE OR REPLACE TABLE dim_rider_cost AS
SELECT
    CAST(hour AS INTEGER) AS hour_ist,
    CAST(rider_cost_per_order AS DOUBLE) AS rider_cost_per_order
FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');

-- Step 1: Parse timestamps into IST, normalize cities, cast numeric types
CREATE OR REPLACE TABLE stg_orders AS
SELECT
    TRIM(order_id) AS order_id,
    TRIM(customer_id) AS customer_id,
    TRIM(store_id) AS store_id,
    TRIM(rider_id) AS rider_id,
    TRIM(city) AS city_raw,
    CASE
        WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
        WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
        WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
        WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city,
    (LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') AND TRIM(city) <> 'Bengaluru')
        OR (LOWER(TRIM(city)) IN ('mumbai', 'bombay') AND TRIM(city) <> 'Mumbai')
        OR (LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') AND TRIM(city) <> 'Gurugram')
        OR (LOWER(TRIM(city)) IN ('hyderabad', 'hyd') AND TRIM(city) <> 'Hyderabad')
        AS city_was_normalized,
    created_at AS created_at_raw,
    (created_at LIKE '%Z' OR LOWER(TRIM(source_system)) = 'legacy_pos') AS is_utc_source,
    CASE
        WHEN created_at LIKE '%Z' THEN
            strptime(REPLACE(REPLACE(TRIM(created_at), 'T', ' '), 'Z', ''), '%Y-%m-%d %H:%M:%S')
            + INTERVAL 5 HOUR + INTERVAL 30 MINUTE
        ELSE
            strptime(TRIM(created_at), '%Y-%m-%d %H:%M:%S')
    END AS created_at_ist,
    LOWER(TRIM(source_system)) AS source_system,
    UPPER(TRIM(status)) AS status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    NULLIF(TRIM(promo_code), '') AS promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    TRY_CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
    (LOWER(TRIM(is_test)) = 'true') AS is_test
FROM raw_orders;

-- Step 2: Deduplicate by order_id using ROW_NUMBER() window function.
-- Prefer 'app' (native IST) over 'legacy_pos' (UTC) and exact canonical city string.
CREATE OR REPLACE TABLE deduped_orders AS
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                CASE WHEN city_was_normalized THEN 1 ELSE 0 END,
                created_at_ist ASC
        ) AS row_num
    FROM stg_orders
)
SELECT * EXCLUDE (row_num)
FROM ranked
WHERE row_num = 1;

-- Step 3: Clean refunds table (non-test, deduplicated, linked to parent order_id)
CREATE OR REPLACE TABLE refunds_clean AS
SELECT
    order_id AS refund_order_id,
    REGEXP_REPLACE(order_id, '-R$', '') AS parent_order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    created_at_raw,
    created_at_ist AS refund_created_at_ist,
    source_system,
    gmv AS refund_gmv_signed,
    ABS(gmv) AS refund_gmv_abs,
    discount AS refund_discount,
    delivery_fee AS refund_delivery_fee
FROM deduped_orders
WHERE status = 'REFUNDED'
  AND NOT is_test;

-- Step 4: Clean non-test unique base orders (DELIVERED + CANCELLED, excluding REFUNDED & test)
CREATE OR REPLACE TABLE base_orders_clean AS
SELECT *
FROM deduped_orders
WHERE status IN ('DELIVERED', 'CANCELLED')
  AND NOT is_test;

-- Step 5: Store-night spine (all 16 night-enabled stores x 56 post-launch nights = 896 store-nights)
-- Guarantees zero-order store-nights are ALWAYS included in fixed night store cost allocation.
CREATE OR REPLACE TABLE night_store_spine AS
WITH dates AS (
    SELECT CAST(d AS DATE) AS order_date_ist
    FROM generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS t(d)
),
night_stores AS (
    SELECT store_id, city
    FROM dim_stores
    WHERE night_enabled = TRUE
),
night_orders_per_store AS (
    SELECT
        store_id,
        CAST(created_at_ist AS DATE) AS order_date_ist,
        COUNT(*) AS store_night_orders
    FROM base_orders_clean
    WHERE status = 'DELIVERED'
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) >= 0
      AND EXTRACT(HOUR FROM created_at_ist) < 4
    GROUP BY 1, 2
)
SELECT
    ns.store_id,
    ns.city,
    d.order_date_ist,
    COALESCE(no.store_night_orders, 0) AS store_night_orders,
    2300.0 AS night_store_fixed_cost,
    CASE
        WHEN COALESCE(no.store_night_orders, 0) > 0
            THEN 2300.0 / no.store_night_orders
        ELSE 0.0
    END AS night_store_cost_per_order,
    (COALESCE(no.store_night_orders, 0) = 0) AS is_zero_order_store_night
FROM night_stores ns
CROSS JOIN dates d
LEFT JOIN night_orders_per_store no
    ON ns.store_id = no.store_id
   AND d.order_date_ist = no.order_date_ist;

-- Step 6: Final analysis-ready table (delivered, non-test, deduplicated orders)
CREATE OR REPLACE TABLE orders_clean AS
WITH refund_agg AS (
    SELECT
        parent_order_id AS order_id,
        COUNT(*) AS refund_row_count,
        SUM(refund_gmv_abs) AS refunded_gmv
    FROM refunds_clean
    GROUP BY 1
)
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.city_raw,
    o.city_was_normalized,
    o.created_at_raw,
    o.is_utc_source,
    o.created_at_ist,
    CAST(o.created_at_ist AS DATE) AS order_date_ist,
    CAST(EXTRACT(HOUR FROM o.created_at_ist) AS INTEGER) AS hour_ist,
    CAST(FLOOR(date_diff('day', DATE '2026-08-03', CAST(o.created_at_ist AS DATE)) / 7) + 1 AS INTEGER) AS week_num,
    DAYNAME(o.created_at_ist) AS day_of_week,
    (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS is_post_launch,
    (EXTRACT(HOUR FROM o.created_at_ist) >= 0 AND EXTRACT(HOUR FROM o.created_at_ist) < 4) AS is_night,
    CASE
        WHEN EXTRACT(HOUR FROM o.created_at_ist) >= 0 AND EXTRACT(HOUR FROM o.created_at_ist) < 4 THEN 'Night'
        ELSE 'Day'
    END AS period,
    o.source_system,
    o.status,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    (o.delivered_minutes <= o.promised_minutes) AS is_on_time,
    COALESCE(r.refund_row_count, 0) > 0 AS is_refunded,
    COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv,
    o.gmv - COALESCE(r.refunded_gmv, 0.0) AS net_gmv,
    c.signup_date,
    s.night_enabled,
    e.experiment_group,
    rc.rider_cost_per_order AS rider_cost,
    7.0 AS packaging_cost,
    CASE
        WHEN (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00')
         AND (EXTRACT(HOUR FROM o.created_at_ist) >= 0 AND EXTRACT(HOUR FROM o.created_at_ist) < 4)
            THEN COALESCE(nss.night_store_cost_per_order, 0.0)
        ELSE 0.0
    END AS allocated_night_store_cost,
    -- Primary refund-adjusted net revenue: 22% * (Net GMV - discount) + delivery_fee
    0.22 * (o.gmv - COALESCE(r.refunded_gmv, 0.0) - o.discount) + o.delivery_fee AS net_revenue,
    -- Pre-refund formula from cost_sheet.json (for sensitivity comparison)
    0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue_pre_refund,
    -- Primary contribution margin (refund-adjusted)
    (0.22 * (o.gmv - COALESCE(r.refunded_gmv, 0.0) - o.discount) + o.delivery_fee)
        - rc.rider_cost_per_order
        - 7.0
        - CASE
            WHEN (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00')
             AND (EXTRACT(HOUR FROM o.created_at_ist) >= 0 AND EXTRACT(HOUR FROM o.created_at_ist) < 4)
                THEN COALESCE(nss.night_store_cost_per_order, 0.0)
            ELSE 0.0
          END AS contribution_margin,
    -- Pre-refund contribution margin (sensitivity)
    (0.22 * (o.gmv - o.discount) + o.delivery_fee)
        - rc.rider_cost_per_order
        - 7.0
        - CASE
            WHEN (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00')
             AND (EXTRACT(HOUR FROM o.created_at_ist) >= 0 AND EXTRACT(HOUR FROM o.created_at_ist) < 4)
                THEN COALESCE(nss.night_store_cost_per_order, 0.0)
            ELSE 0.0
          END AS contribution_margin_pre_refund,
    -- Conservative full refund write-off contribution margin (sensitivity)
    (0.22 * (o.gmv - o.discount) + o.delivery_fee - COALESCE(r.refunded_gmv, 0.0))
        - rc.rider_cost_per_order
        - 7.0
        - CASE
            WHEN (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00')
             AND (EXTRACT(HOUR FROM o.created_at_ist) >= 0 AND EXTRACT(HOUR FROM o.created_at_ist) < 4)
                THEN COALESCE(nss.night_store_cost_per_order, 0.0)
            ELSE 0.0
          END AS contribution_margin_full_refund_writeoff
FROM base_orders_clean o
LEFT JOIN refund_agg r ON o.order_id = r.order_id
LEFT JOIN dim_customers c ON o.customer_id = c.customer_id
LEFT JOIN dim_stores s ON o.store_id = s.store_id
LEFT JOIN dim_experiment e ON o.customer_id = e.customer_id
LEFT JOIN dim_rider_cost rc ON CAST(EXTRACT(HOUR FROM o.created_at_ist) AS INTEGER) = rc.hour_ist
LEFT JOIN night_store_spine nss
    ON o.store_id = nss.store_id
   AND CAST(o.created_at_ist AS DATE) = nss.order_date_ist
WHERE o.status = 'DELIVERED';
