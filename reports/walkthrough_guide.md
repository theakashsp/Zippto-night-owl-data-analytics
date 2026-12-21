# 20-Minute AI Walkthrough Guide — Zippto Night Owl Analytics

**Competition:** India AI Open — Round 2 | Data Analyst (Gen AI)  
**Weighting:** 50% Project Quality + 50% Live 20-Minute Technical Walkthrough  
**Repository:** [github.com/theakashsp/Zippto-night-owl-data-analytics](https://github.com/theakashsp/Zippto-night-owl-data-analytics)

---

## Pacing Overview (20 Minutes Total)

| Part | Topic | Time | Key Artifact to Show |
|---:|---|---:|---|
| 1 | Business problem & architecture | 2 min | `README.md` Mermaid diagram |
| 2 | Data cleaning decisions & traps caught | 3 min | `sql/01_data_cleaning.sql` + Data Quality Trust Center |
| 3 | Unit economics & refund sensitivity | 3 min | `sql/03_unit_economics.sql` + Night vs Day / City page |
| 4 | SQL analysis & 12 business questions | 2.5 min | `sql/02_business_questions.sql` + Q1–Q12 tab |
| 5 | Experiment design, novelty decay & stats | 3 min | `src/experiment_analysis.py` + Experiment page |
| 6 | Live dashboard demonstration | 2.5 min | `http://localhost:8501` (Filters, Heatmap, Simulator, Ask the Data) |
| 7 | CFO recommendation & executive memo | 2 min | `reports/cfo_memo.pdf` |
| 8 | AI usage, real bugs caught & human judgment | 2 min | `reports/ai_judgment.md` |

---

## Part 1 — Business Problem & Architecture (2 min)
- Zippto launched **00:00–04:00 IST** grocery delivery on **28 Sep 2026** (Week 9 of 16) in 4 cities (**Bengaluru, Mumbai, Gurugram, Hyderabad**) and waived the ₹25 night fee for half of 42,000 users.
- **Tension:** CFO worries night orders lose money; Growth believes free delivery builds lasting habits.
- **Architecture:** Raw CSV/JSON (`data/raw/`, git-ignored) → DuckDB SQL cleaning (`sql/01`) → 14 runtime validations (`src/data_validation.py`) → SQL Q1–Q12 + unit economics + customer-level stats → compact anonymized cubes (`agg_*.parquet`, <1.5 MB) → Streamlit + Plotly SaaS BI app (`dashboard/app.py`).
- **Why DuckDB + Streamlit:** Zero-server SQL analytics with CTEs/window functions/exact reconciliation, and zero-login public dashboard hosting.

## Part 2 — Data Cleaning Decisions (3 min)
- **340,249 raw rows → 316,981 clean delivered orders** (`173,726` post-launch, `29,343` night).
- **Trap #1 — Duplicate key:** `3,702` duplicate `order_id`s (each appearing twice). Exact full-row dedup misses **2,569 pairs** because `source_system` (`1,547` pairs) or `city` spelling (`1,794` pairs) differ. Fixed via `ROW_NUMBER() OVER (PARTITION BY order_id ...)` preferring native `app` IST + canonical city.
- **Trap #2 — Mixed timezones:** `102,224` `legacy_pos` rows end in `Z` (UTC). Converting `+05:30` **exactly once** recovers `8,769` night orders without double-shifting `app` IST rows.
- **Trap #3 — Refund timestamps:** `10,005` unique `-R` refund rows are stamped **exactly +360 minutes (+6 h)** after their parent `DELIVERED` order (even pushing 36 rows onto `2026-11-23`!). Linking refunds via `REGEXP_REPLACE(order_id, '-R$', '')` ensures night refunds stay attributed to Night (`₹3,374,553.45` conserved to the paisa, `0` orphans).
- **Also handled:** `102,359` non-canonical city spellings (13 variants → 4 cities), `917` raw QA test rows (`900` unique, `C_TEST_QA`, `gmv = ₹1`), `8,661` unique cancelled orders excluded from delivered KPIs.

## Part 3 — Contribution Margin & Unit Economics (3 min)
- **Primary formula (refund-adjusted):** `Net Revenue = 22% × (GMV − refunded_GMV − discount) + delivery_fee`
- `CM = Net Revenue − Rider Cost − ₹7 Packaging − Allocated Night Store Cost`.
- **Full store-night spine:** `CROSS JOIN` of `16` night-enabled stores × `56` nights = **`896` store-nights** = **`₹20,60,800`** fixed cost (`0` zero-order store-nights in this window, but spine guarantees zero-order nights are always charged).
- **Night vs Day (Weeks 9–16):** Night **`−₹24.36/order`** (`−₹7.15 L`) vs Day **`+₹94.88/order`** (`+₹1.37 Cr`).
- **Refund sensitivity:** Pre-refund literal formula = `−₹21.52/ord` | Primary refund-adjusted = `−₹24.36/ord` | 100% refund write-off = `−₹34.44/ord`.
- **Per-order vs total loss:** **Hyderabad** is worst **per order** (`−₹54.67/ord`), whereas **Gurugram** has the largest **total loss** (`−₹2,80,221.90` vs `−₹2,76,700.42`).
- **Reconciliation proof:** Night CM matches identically (`MaxDiff = 0.00000000`) across SQL, cube, sum of hours, and sum of cities.

## Part 4 — SQL Analysis & 12 Business Questions (2.5 min)
Walk through `sql/02_business_questions.sql` highlights:
- Q1: `316,981` delivered orders • Q2: Bengaluru #1 (`₹3.21 Cr`), Mumbai #2 (`₹2.92 Cr`), Gurugram #3 (`₹1.70 Cr`), Hyderabad #4 (`₹1.68 Cr`).
- Q3: `16.89%` night share • Q4: AOV `₹475.08` Night vs `₹575.30` Day • Q5: On-time `80.31%` Night vs `66.58%` Day.
- Q6: CM `−₹24.36` Night vs `+₹94.88` Day • Q7: Hyderabad `−₹54.67/ord` • Q8: Repeat rate `85.72%` (`7,687 / 8,968`).
- Q9: Refund rate `2.72%` Night vs `1.81%` Day • Q10: `3,702` dups • Q11: `102,224` UTC rows • Q12: `0.7467` vs `0.6501` (`+14.85%`).

## Part 5 — Experiment Design & Statistical Results (3 min)
- **Randomization unit:** Customer (`n = 42,000`: `21,098` `free_delivery` vs `20,902` `control`), **all assigned users in denominator**.
- **Why not order-level tests:** Repeat orders from the same customer are correlated — treating orders as independent understates standard errors and inflates significance. We used two-proportion z-test (conversion), Welch t + customer bootstrap (orders/user, CM/user), and **customer-cluster ratio bootstrap** (`2,000` resamples) for AOV & CM/order.
- **SRM & Balance:** No SRM (`χ² = 0.915, p = 0.339`). City (`p = 0.493`), pre-launch orders (`p = 0.826`), and pre-launch GMV (`p = 0.534`) balanced; minor 2.95-day tenure difference (`p = 0.0088`).
- **Key twist:** Pooled frequency lift **`+14.85%`** (`p < 0.0001`), **BUT** weekly lift decayed linearly from **`+36.57% (Wk 9)` → `−0.03% (Wk 16)`** (`slope = −4.26 pp/wk, R² = 0.814, p = 0.0022`). Conversion (`+0.35 pp, p = 0.377`) was **not significant**.
- **Why more orders ≠ more profit:** Waiving the ₹25 fee dropped CM/order by **`−₹24.57/order`** (`−₹35.74` vs `−₹11.17`) and cut variable CM/assigned user by **`−33.13%`** (`₹25.71` vs `₹38.44`).

## Part 6 — Dashboard Demonstration (2.5 min)
1. **Executive Overview:** 9 KPI cards, dynamic verdict, trends, 5-category automated Insight Engine.
2. **Night vs Day:** Quick 9-band hour selector, Day×Hour heatmap, hourly CM, store-night distribution.
3. **City Performance:** 4 city cards, dual per-order vs total loss distinction, **City × 00:00–03:00 CM Heatmap**.
4. **Experiment Analysis:** Significance badges (`Statistically Significant` / `Not Statistically Significant`), CI forest plot, novelty decay curve.
5. **Bonus Intelligence:** Adjust **Night Operations Simulator** live (`₹0 → ₹25` fee!) to show profitability flip; show 4-week forecast & Daytime Spillover (`p = 0.960`, no spillover!).
6. **Ask the Data:** Click a supported query, show SQL + business interpretation, then test `"What is the weather in Tokyo?"` (unsupported warning) and `"DROP TABLE orders_clean"` (blocked security error).
7. **Trust Center:** 14/14 assertions, explicit DQ score formula, Q1–Q12 CSV & Exec Summary PDF downloads.

## Part 7 — CFO Recommendation (2 min)
Show `reports/cfo_memo.pdf` (1 page):
- **Decision:** **MODIFY & FOCUS** (neither shut down all cities nor keep blanket free delivery).
- **Control-arm proof:** Under ₹25 fees, **Bengaluru (`+₹7.57/ord`)** and **Mumbai (`+₹1.33/ord`)** are already profitable!
- **3 measurable actions:** (1) Sunset blanket free delivery; reinstate ₹25 fee / free ≥₹699; (2) Pilot consolidating Hyderabad & Gurugram 4 → 2 night hubs (saves `₹5.15 L / 8 wks`, guard SLA ≥75%); (3) Lift night AOV to ₹550+ and cut 03:00–04:00 refund rate (`3.26% → ≤2.00%`).

## Part 8 — AI Usage, Real Bugs Caught & Human Judgment (2 min)
Be completely honest:
- AI accelerated scaffolding, DuckDB SQL boilerplate, bootstrap code, and Plotly/Streamlit UI.
- **Actual mistakes caught during development:**
  1. Initial profiling script guessed `placed_at` instead of `created_at` (`BinderException` → fixed by running `DESCRIBE` first).
  2. DuckDB 2.0 returned `decimal.Decimal` for `SUM(2300.0)`, crashing `abs(spine_cost - alloc_cost)` with `TypeError` → fixed by explicit `float(...)` casts.
  3. Streamlit auto-discovered `dashboard/pages/` creating a duplicate blank-page menu → fixed by renaming to `dashboard/views/` + `.streamlit/config.toml` (`showSidebarNavigation = false`).
  4. Old Ask the Data silently fell back on unsupported/SQL-injection text → rebuilt with strict read-only validation and explicit `unsupported` / `blocked` responses.
- **Human judgment:** Refund treatment choice (reporting all 3 sensitivities), disaggregating city × fee arm instead of giving a blunt binary recommendation, and flagging minor tenure imbalance + naive lag-7 forecast beating OLS MAE (`17.21` vs `23.60`).

---

## Likely Evaluator Questions & Strong Answers

1. **"Why did you NOT deduplicate using `SELECT DISTINCT *`?"**  
   Because `1,547` duplicate pairs differ in `source_system` (`app` vs `legacy_pos`) and `1,794` differ in `city` spelling. `SELECT DISTINCT *` misses `2,569` duplicates; deduplicating on `order_id` with `ROW_NUMBER()` catches all `3,702`.
2. **"If night repeat rate is 85.72%, why doesn't Growth win?"**  
   85.72% is conditional on already ordering at night (`8,968 / 42,000 = 21.4%` of users). Free delivery did *not* significantly move conversion (`+0.35 pp, p = 0.377`), its frequency lift vanished by Week 16 (`−0.03%`), and there is no daytime spillover (`p = 0.960`).
3. **"Why is Hyderabad −₹54.67/order but Gurugram loses more total money?"**  
   Gurugram has slightly more night orders (`5,239` vs `5,061`) at nearly the same per-order loss (`−₹53.49` vs `−₹54.67`), so `5,239 × −53.49 = −₹2,80,222` exceeds `5,061 × −54.67 = −₹2,76,700`.
4. **"How do you protect Ask the Data from prompt injection or destructive SQL?"**  
   The user never executes arbitrary SQL. Inputs map only to 15 predefined templates validated by `validate_readonly_sql()` (single `SELECT`/`WITH`, rejects DDL/DML/multi-statements) on an isolated in-memory DuckDB instance with anonymized cubes only.
5. **"Did you account for zero-order store-nights?"**  
   Yes — `night_store_spine` cross-joins all 16 night-enabled stores × 56 nights (`896` store-nights = `₹20,60,800`). In this dataset all 16 stores had ≥10 orders every night (`0` zero-order store-nights), and the spine guarantees future zero-order nights are still charged.
6. **"If you remove free delivery, won't order volume drop?"**  
   That's the key fee-elasticity risk noted in the CFO memo. However, Week 16 lift had already decayed to `−0.03%`, suggesting steady-state volume is already close to the control baseline — and we recommend monitoring weekly post-sunset retention as a guardrail.
