# AI Judgment & Validation Report — Zippto Night Owl

This document honestly records how AI assisted development during India AI Open Round 2, how outputs were verified against raw data, real errors caught and fixed, and where human business judgment remained indispensable.

## 1. Where AI Tools Were Used

- **Code scaffolding & modular architecture:** Accelerating creation of `src/` modules, SQL queries (`sql/01–04`), Pytest test suite, Streamlit dashboard pages, and Plotly chart helpers.
- **SQL & statistical scripting:** Structuring DuckDB window-function deduplication, cross-joined store-night spines, customer-cluster bootstrap confidence intervals, and OLS trend + day-of-week forecasting.
- **Documentation formatting:** Drafting structured reports, Mermaid architecture diagrams, and executive memo layouts once exact verified numbers were computed.

## 2. How AI-Generated Code & Queries Were Validated

No number from any AI draft or example was trusted directly. Every metric was verified via:
1. **Automated SQL–Python reconciliation (`tests/test_business_metrics.py`):** Verified `orders_clean` (316,981), duplicate removals (3,702), UTC row count (102,224), refund conservation (₹3,374,553.45 exact), and night store fixed cost (₹2,060,800.00 across 896 store-nights).
2. **14 runtime integrity assertions (`src/data_validation.py`):** Checked uniqueness, canonical cities, night/day boundary rules (`00:00` inclusive, `04:00` exclusive), zero orphan refunds, zero test leaks, FK completeness, and SLA flags.
3. **Unit tests (`pytest`):** 11/11 tests covering city normalization, UTC→IST midnight crossover (no double shifting), refund linking, CM formulas across 3 refund sensitivity modes, z-tests, and cluster bootstrap CIs.
4. **Raw-data cross-checking:** Direct inspection of sample duplicate pairs, `-R` refund timestamps, and `2026-11-23` boundary rows in DuckDB before finalizing logic.

## 3. Actual Errors Caught During Development & How They Were Fixed

1. **Wrong timestamp column name in initial profiling script.**  
   During initial exploration, the AI-drafted profiling script queried `placed_at` instead of inspecting the schema first; DuckDB raised a `BinderException` showing the real column name is `created_at`.  
   *Fix:* Printed `DESCRIBE` schemas for every CSV before querying and standardized on `created_at` → `created_at_ist`.
2. **DuckDB `DECIMAL` vs Python `float` comparison failure in validation (`src/data_validation.py`).**  
   After running `01_data_cleaning.sql`, `SUM(2300.0)` in DuckDB 2.0 returned `decimal.Decimal`, causing `abs(spine_cost - alloc_cost)` to crash with `TypeError: unsupported operand type(s) for -: 'decimal.Decimal' and 'float'`.  
   *Fix:* Explicitly cast SQL monetary reconciliation values with `float(...)` in both `src/data_validation.py` and `tests/test_business_metrics.py`, then re-ran the full pipeline and pytest suite.
3. **Streamlit auto-discovered `dashboard/pages/` duplicate menu.**  
   During the v2.0 UI redesign, Streamlit automatically scanned `dashboard/pages/*.py` and rendered an unstyled duplicate menu whose links executed view modules directly as blank pages.  
   *Fix:* Renamed `dashboard/pages/` → `dashboard/views/`, added `.streamlit/config.toml` with `showSidebarNavigation = false`, and added a `[data-testid="stSidebarNav"]` CSS safeguard in `dashboard/theme.py`.
4. **Silent fallback in initial Ask the Data prototype.**  
   The first version of `bonus_insights.py` routed unrecognized or destructive text (e.g., `"What is the weather in Tokyo?"` or `"DROP TABLE orders_clean"`) silently to the worst-city query with a success banner.  
   *Fix:* Centralized 15 validated read-only SQL templates in `src/bonus_analysis.py` with `validate_readonly_sql()`, explicit `unsupported` / `blocked` responses, and unit tests in `tests/test_ask_the_data.py`.
5. **Avoiding two subtle analytical traps identified during raw-data profiling.**  
   - *Exact full-row dedup trap:* Naive full-row deduplication would have missed **2,569 of 3,702 duplicate `order_id`s** because `source_system` and `city` spellings differed across duplicate pairs. We switched to `ROW_NUMBER() OVER (PARTITION BY order_id ...)` after parsing IST timestamps.
   - *Refund timestamp trap:* Every `-R` refund row is stamped **exactly +360 minutes (+6 hours)** after its parent order, pushing night refunds into daytime hours (and pushing 36 rows onto `2026-11-23`). We linked refunds to parent `order_id` before night/day classification and date windowing.

## 4. Decisions That Required Human Judgment

- **Refund treatment in Contribution Margin:** `cost_sheet.json` states `22% of (GMV − discount) + delivery fee` without explicitly specifying refund handling. Rather than ignoring refunds or silently deducting 100%, we selected **refund-adjusted goods margin** (`22% × (GMV − refunded_GMV − discount) + delivery fee`) as the primary metric and transparently reported **both** the literal pre-refund formula (−₹21.52) and full write-off (−₹34.44) as sensitivities.
- **Choosing "Modify & Focus" over binary Shut Down / Continue:** Pooled night CM (−₹24.36) looks alarming, while raw repeat rate (85.72%) looks exciting. Disaggregating by **city × experiment arm** revealed that Bengaluru (+₹7.57) and Mumbai (+₹1.33) are already profitable at ₹25 fees, while Week 16 lift collapsed to −0.03%.
- **Honest reporting of model limits & minor balance checks:** Reporting the naive lag-7 seasonal baseline beating OLS on holdout MAE (17.21 vs 23.60) and flagging the 2.95-day signup tenure imbalance (*p* = 0.0088) rather than glossing over inconvenient findings.
