# Data Quality Report — Zippto Night Owl

**Source file:** `orders.csv` (340,249 raw rows) + dimensions (`customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`).  
**Pipeline SQL:** [sql/01_data_cleaning.sql](../sql/01_data_cleaning.sql)  
**Validation checks:** 14 / 14 passed (`src/data_validation.py`).

## 1. Key Data-Quality Findings

1. **Duplicate records cannot be caught by exact full-row deduplication.**  
   There are **3,702 duplicate `order_id`s** (each appearing exactly twice, 3,702 extra rows). In **1,547 pairs** `source_system` differs (`app` vs `legacy_pos`), and in **1,794 pairs** `city` spelling differs (e.g., `Gurugram` vs `Gurgaon`). All pairs agree 100% on customer, store, rider, GMV, discount, delivery fee, status, SLA minutes, and **parsed IST timestamp**. Exact full-row dedup would have caught only 1,133 rows and left **2,569 duplicates** in the dataset!
2. **Mixed UTC and IST timestamps.**  
   Exactly **102,224 raw rows** (`30.04%`) come from `legacy_pos` and carry ISO-8601 UTC timestamps ending in `Z`. The remaining **238,025 rows** come from `app` and are already in IST (`YYYY-MM-DD HH:MM:SS`). Converting UTC → IST (`+05:30`) exactly once recovers **8,769 night orders** that would otherwise appear in the wrong hour/day.
3. **Inconsistent city spellings.**  
   **102,359 raw rows** use non-canonical variants across **13 distinct strings** mapped cleanly to 4 canonical cities:
   - `Bengaluru`, `bengaluru`, `Bangalore`, `BLR` → **Bengaluru**
   - `Mumbai`, `mumbai`, `Bombay` → **Mumbai**
   - `Gurugram`, `gurugram`, `Gurgaon` → **Gurugram**
   - `Hyderabad`, `hyderabad`, `Hyd` → **Hyderabad**
4. **Refunds are separate `-R` rows stamped +6 hours later.**  
   There are **10,128 raw `REFUNDED` rows** (**10,005 unique** after deduplication). Every refund carries a `-R` suffix on `order_id` (e.g., `O0161157-R`), negative GMV (`discount = 0`, `delivery_fee = 0`), links 100% to a `DELIVERED` parent order (**0 orphans**), and is timestamped **exactly 360 minutes (6 hours)** after its parent order. Therefore, classifying refunds by their own timestamp would wrongly label night refunds as day refunds (including 36 refund rows stamped on `2026-11-23`!). Linking refunds to parent `order_id` preserves exact attribution.
5. **QA test orders.**  
   **917 raw rows** (**900 unique**: 870 `DELIVERED`, 30 `CANCELLED`) have `is_test = True`, `customer_id = C_TEST_QA`, prefix `T`, and `gmv = ₹1.00`. All excluded from analysis.
6. **Cancelled orders.**  
   **8,661 unique non-test `CANCELLED` rows** retained in `base_orders_clean` for auditability and excluded from delivered-only KPIs.

## 2. Before / After Cleaning Audit Table

| Issue | Raw count | Affected rows | Cleaning action | Final count |
|---|---:|---:|---|---:|
| Raw order rows ingested | 340,249 | 340,249 | Loaded all columns as VARCHAR first, cast explicitly | 340,249 |
| Duplicate order rows (by `order_id`) | 3,702 | 3,702 | Removed via `ROW_NUMBER()` preferring `app` IST & canonical city | 336,547 |
| — Duplicate delivered (non-test) | 3,461 | 3,461 | Removed duplicate delivered records | 316,981 |
| — Duplicate refunds (non-test) | 123 | 123 | Removed duplicate `-R` refund records | 10,005 |
| — Duplicate cancelled (non-test) | 101 | 101 | Removed duplicate cancelled records | 8,661 |
| — Duplicate test rows | 17 | 17 | Removed duplicate QA test rows | 900 |
| UTC timestamps (`legacy_pos`, `...Z`) | 102,224 | 102,224 | Converted UTC → IST (+05:30) once; 8,769 night orders recovered | 0 |
| Non-canonical city spellings | 102,359 | 102,359 | Mapped 13 raw variants into 4 canonical cities | 0 |
| Test orders (`is_test=True`, `C_TEST_QA`) | 917 | 900 | Excluded QA test orders (`gmv = ₹1`, prefix `T`) | 0 |
| Refund rows (`-R` negative GMV) | 10,128 | 10,005 | Separated & linked to parent `DELIVERED` `order_id` | 10,005 |
| Orphan refund rows | 0 | 0 | Verified every refund links to a valid parent order | 0 |
| Cancelled orders (non-test, unique) | 8,661 | 8,661 | Retained in `base_orders_clean`; excluded from delivered KPIs | 0 |
| Delivered orders retained (16 weeks) | 316,981 | 316,981 | Final clean analysis table (`orders_clean`) | 316,981 |
| Missing `delivered_minutes` (delivered) | 0 | 0 | Verified SLA completeness on all delivered orders | 0 |
| Optional null `promo_code` | 259,991 | 259,991 | Expected when no promo applied (kept as NULL) | 259,991 |
| Referential integrity failures (cust/store/rider) | 0 | 0 | Verified 100% FK match across all dimension tables | 0 |
| Cross-table city mismatches | 0 | 0 | Verified normalized order city matches store, customer, rider | 0 |

## 3. Automated Validation Results

All 14 automated assertions in `src/data_validation.py` passed:
- `unique_order_id`: 316,981 rows = 316,981 unique IDs
- `refund_sum_conservation`: `refunds_clean` = ₹3,374,553.45 = `orders_clean` joined sum
- `store_night_spine_complete`: 896 store-nights (16 night-enabled stores × 56 post-launch nights)
- `night_store_cost_reconciliation`: ₹2,060,800.00 spine = ₹2,060,800.00 allocated
- `canonical_cities`, `night_day_classification`, `no_pre_launch_night_orders`, `referential_integrity`, `sla_flag_integrity`: 0 errors
