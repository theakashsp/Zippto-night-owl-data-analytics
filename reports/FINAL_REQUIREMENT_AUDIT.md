# Final Master Requirement Audit — Zippto Night Owl (India AI Open Round 2)

**Audit Date:** 22 December 2026  
**Auditor Scope:** Strict, evidence-based, read-only audit prior to any further modifications. No source, SQL, dashboard, or report files were modified during this audit.  
**Independent Recalculation:** Performed directly from `data/raw/*` (`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`) without trusting pipeline outputs.

---

## A. Executive Audit Summary

- **Overall Project Status:** **Technically strong & analytically accurate** — all core calculations reconcile to `0.00` against independent raw-data recalculation. A few **submission-readiness gaps (P1)** and **engineering/hardcoded-prose cleanups (P2/P3)** remain before final submission.
- **Critical Calculation Errors (P0):** **None found.** Every M1–M4 number matches independent raw recalculation, DuckDB SQL, `agg_orders_cube.parquet`, `summary_metrics.json`, Word/PDF reports, and live dashboard output.
- **Major Missing Requirements (P1):**
  1. **No live, verified public Streamlit Community Cloud URL** (`http://localhost:8501` works; GitHub is synced at `77d40bb`; public `*.streamlit.app` deployment is pending manual click at `share.streamlit.io`).
  2. **No live browser screenshots embedded** in `reports/Zippto_Night_Owl_Project_Report.docx` (Section 9) or `README.md` (Chrome remote debugging unavailable during audit; zero fake screenshots included).
- **Submission Readiness:** **Ready to deploy & polish (Not yet fully submitted)** — core analytical solution is complete; deploying the public URL, capturing real dashboard screenshots, and optionally cleaning the P2/P3 items below will make the submission airtight.

> **Important Note on Q11/Q12 Wording:** The audit prompt phrased Q11 as experiment orders/user and Q12 as lift %. The **official `data/raw/questions.md`** specifies **Q11 = raw rows stamped in UTC (`102,224`)** and **Q12 = experiment night orders per assigned user (`0.7467` vs `0.6501`) AND % lift (`+14.85%`)**. This project correctly follows the official `data/raw/questions.md`.

---

## B. Milestone Scorecard (Internal Estimates — Not Official Competition Scores)

| Milestone | Max Points | Verified Status | Evidence | Estimated Points* |
|---|---:|---|---|---:|
| **M1 Data Quality** | 12 | **PASS** | All 10 checks independently verified (`340,249 → 316,981`), 14/14 assertions pass, full audit table | 12 / 12 |
| **M2 Unit Economics** | 18 | **PASS** | Cost sheet exact (`22%`, `₹7`, `₹2,300`), 896 store-nights spine, 3 refund sensitivities, `0.00` SQL↔Cube↔Hours↔Cities diff | 18 / 18 |
| **M3 12 Business Questions** | 20 | **PASS** | All 12 official `questions.md` answers match independent raw recalculation & executable SQL | 20 / 20 |
| **M4 Experiment Analysis** | 20 | **PASS** | Customer-level randomization (`n=42,000`), SRM, balance checks, z-test, cluster bootstrap CIs, weekly novelty decay | 19–20 / 20 |
| **M5 Interactive Dashboard** | 12 | **PARTIAL** | 7 views verified via `AppTest` (`exc=0`, 25 charts, 10 downloads, filters/reset work); **public URL not yet deployed/verified** | 9–10 / 12 |
| **M6 CFO Recommendation Memo** | 10 | **PASS** | `cfo_memo.pdf` verified **1 page** + visual render checked; `CFO_Recommendation_Memo.docx` XML valid (**1-page print layout unverified in Word**) | 9–10 / 10 |
| **M7 AI Judgment** | 8 | **PASS** | `AI_Judgment_Report.docx` + `ai_judgment.md`: honest scope, 4 real bugs caught, no false LLM claims | 8 / 8 |
| **Total** | **100** | | *Internal engineering estimate only — competition awards 50% project + 50% live walkthrough* | **95–98 / 100** |

---

## C. Requirement-by-Requirement Audit Checklist

### M1 — Data Quality Checks

| Check | Expected Behaviour | Actual Behaviour | Status | Evidence |
|---|---|---|---|---|
| Duplicate order detection & removal | Deduplicate by `order_id` (not full-row) | Removed `3,702` duplicate `order_id` rows (catching `2,569` pairs where `source_system` or `city` differed) | **PASS** | `sql/01_data_cleaning.sql`, independent script (`340,249 − 336,547 = 3,702`) |
| Test-order exclusion | Identify & exclude QA test orders | Excluded `917` raw (`900` unique: `is_test=True`, `C_TEST_QA`, `gmv=₹1`) | **PASS** | Independent count = `900` unique; `no_test_orders` validation passes |
| City spelling standardization | Standardize variants to 4 canonical cities | Mapped 13 variants (`BLR`, `Bangalore`, `Bombay`, `Gurgaon`, `Hyd`, etc.) → 4 canonical cities; `0` unmapped | **PASS** | Independent check: `Unmapped cities: 0` |
| UTC & IST timestamp normalization | Convert UTC once without double-shifting IST | `102,224` `legacy_pos` (`...Z`) shifted `+05:30` once; `238,025` `app` IST rows untouched | **PASS** | `test_timestamp_conversion_no_double_shift`, raw count = `102,224` |
| Night / Day classification | Night `00:00 ≤ hour < 04:00 IST` | Exact match; `0` pre-launch night orders; `0` misclassified | **PASS** | `night_day_classification` & `no_pre_launch_night_orders` assertions |
| Since-launch filtering | `>= 2026-09-28 00:00:00 IST` | `173,726` post-launch delivered orders (`29,343` night) | **PASS** | Independent raw calculation exact match |
| Refund separation & linkage | Separate `-R` rows linked to parent `order_id` | `10,005` unique refunds linked (`0` orphans, `₹3,374,553.45` exact); `+360 min` timestamp trap avoided | **PASS** | `zero_orphan_refunds` & `refund_sum_conservation` pass |
| Missing values & data types | Explicit casting, SLA completeness check | Loaded as `VARCHAR` first; `0` missing `delivered_minutes` on delivered rows; `promo_code` NULL expected | **PASS** | `agg_data_quality_audit.csv`, `sla_flag_integrity` pass |
| Final dataset validation | Dynamic checks from real data | 14/14 assertions pass in `src/data_validation.py` | **PASS** | Pipeline log verified |

### M2 — Unit Economics Checks

| Check | Status | Evidence |
|---|---|---|
| Dynamic cost file loading (`cost_sheet.json`, `cost_rider_by_hour.csv`) | **PARTIAL** | Python (`src/config.py`) reads JSON dynamically; **SQL literals** (`0.22`, `7.0`, `2300.0`) are hardcoded in `sql/01_data_cleaning.sql` & `sql/03_unit_economics.sql` (values match JSON today) |
| Full store-night spine incl. zero-order store-nights | **PASS** | `16 × 56 = 896` store-nights (`0` zero-order store-nights in window; `₹20,60,800.00` exact) |
| Refund treatment consistency + sensitivity | **PASS** | Primary refund-adjusted (`−₹24.36` Night / `+₹94.88` Day); Literal pre-refund (`−₹21.52` / `+₹97.17`); Full write-off (`−₹34.44` / `+₹86.76`) |
| City, Hour, Store-night reconciliation | **PASS** | SQL = Cube = Sum(Hours) = Sum(Cities): Night `−₹714,893.05` (`diff=0.00000000`), Day `+₹13,699,481.55` (`diff=0.00000013`) |
| Per-order vs total loss distinction | **PASS** | Hyderabad worst per order (`−₹54.67/ord`) vs Gurugram largest total loss (`−₹2,80,221.90`) |

### M3 — All 12 Official Business Questions (`data/raw/questions.md`)

| Q# | Official Question | Actual Implementation | Independent Recalc | Dashboard / JSON Answer | Status |
|---:|---|---|---|---|---|
| 1 | Delivered orders (all 16 weeks) | `sql/02` Q1 (`orders_clean`) | **316,981** | **316,981** | **PASS** |
| 2 | Net GMV by city since launch (ranked) | `sql/02` Q2 | BLR ₹3,21,23,771.74; MUM ₹2,91,64,027.49; GUR ₹1,70,17,372.66; HYD ₹1,68,15,852.52 | Exact match | **PASS** |
| 3 | Night-order share since launch (%) | `sql/02` Q3 | **16.89%** (`29,343 / 173,726`) | **16.89%** | **PASS** |
| 4 | AOV — Night vs Day | `sql/02` Q4 | Night **₹475.08** \| Day **₹575.30** | Exact match | **PASS** |
| 5 | On-time delivery % — Night vs Day | `sql/02` Q5 | Night **80.31%** \| Day **66.58%** | Exact match | **PASS** |
| 6 | CM per order — Night vs Day | `sql/02` Q6 | Night **−₹24.36** \| Day **+₹94.88** (pre-refund: −₹21.52 / +₹97.17) | Exact match | **PASS** |
| 7 | Worst city for night CM/order | `sql/02` Q7 | **Hyderabad (−₹54.67/ord)** | Exact match | **PASS** |
| 8 | Night repeat rate (≥2 night orders) | `sql/02` Q8 | **85.72%** (`7,687 / 8,968`) | **85.72%** | **PASS** |
| 9 | Refund rate (GMV) — Night vs Day | `sql/02` Q9 | Night **2.72%** \| Day **1.81%** | Exact match | **PASS** |
| 10 | Duplicate order rows removed | `sql/02` Q10 | **3,702** | **3,702** | **PASS** |
| 11 | Raw rows stamped in UTC | `sql/02` Q11 | **102,224** | **102,224** | **PASS** |
| 12 | Experiment orders/user & % lift | `sql/02` Q12 | `free_delivery` **0.7467** \| `control` **0.6501** \| **+14.85%** | Exact match | **PASS** |

### M4 — Experiment Analysis

| Check | Status | Evidence |
|---|---|---|
| Customer-level randomization (`n=42,000`, all zero-order users in denominator) | **PASS** | `21,098` `free_delivery` vs `20,902` `control`; `LEFT JOIN` in SQL & Python |
| SRM & balance checks (city, tenure, pre-launch orders & GMV) | **PASS** | SRM `χ²=0.915, p=0.3389`; City `p=0.4925`; Pre orders `p=0.8257`; Pre GMV `p=0.5337`; minor tenure diff `p=0.0088` honestly disclosed |
| Conversion, frequency, AOV, CM + 95% CIs + p-values | **PASS** | Two-proportion z-test, Welch t + customer bootstrap, cluster ratio bootstrap (`2,000` resamples) |
| Weekly novelty analysis (Weeks 9–16) | **PASS** | `+36.57% (Wk 9) → −0.03% (Wk 16)`, slope `−4.26 pp/wk, R²=0.814, p=0.0022` |
| Dynamic prose in Experiment View callout | **PARTIAL** | Callout text in `dashboard/views/experiment_analysis.py` hardcodes full-cohort stats (`+14.85%`, `−0.03%`, `p=0.377`, `−₹24.57`) even when City/Week filters narrow charts |

### M5 — Dashboard & Bonus Features

| Component | Status | Evidence |
|---|---|---|
| All 7 views render cleanly (`exc=0`) | **PASS** | `AppTest`: Overview (5 charts), Night/Day (7), City (6), Experiment (4), Bonus (2, 5 downloads), Ask the Data (chat UI), Trust Center (1 chart, 5 downloads) |
| Empty filter state, Reset Filters, Simulator slider | **PASS** | Verified in `AppTest` (`warnings=1 → 0`, `exc=0`) |
| Live public Streamlit Cloud URL | **FAIL / MISSING** | Not deployed yet (manual click at `share.streamlit.io` required) |
| Live browser screenshots in DOCX/README | **UNVERIFIED / PENDING** | Chrome remote debugging not enabled during audit |
| Bonus A — Daytime behaviour of night customers | **PASS** | `3.439` vs `3.437` (`p=0.960`), DiD (`p=0.089`), randomized arm (`p=0.275`), selection bias explained |
| Bonus B — 4-week night demand forecast | **PASS** | Pure `np.linalg.lstsq` OLS trend + day-of-week; 42d train / 14d val split; MAPE `4.61%`; lag-7 naive MAE `17.21` honestly disclosed |
| Bonus C — Ask the Data | **PASS (Template-based)** | Valid/unsupported/blocked/filtered all verified (`exc=0`); strictly read-only (`validate_readonly_sql`); **NOT an LLM** (honestly documented) |

### M6, M7, Documentation & Execution Checks

| Item | Status | Evidence |
|---|---|---|
| M6 `reports/cfo_memo.pdf` | **PASS** | Verified 1 page, visually inspected via render |
| M6 `reports/CFO_Recommendation_Memo.docx` | **PARTIAL / UNVERIFIED** | ZIP/XML valid, no placeholders, accurate numbers; 1-page Print Layout visual fit not verified in Word |
| M7 `reports/AI_Judgment_Report.docx` + `ai_judgment.md` | **PASS** | Honest, 4 real bugs caught, zero false LLM claims |
| `reports/Zippto_Night_Owl_Project_Report.docx` | **PARTIAL** | 119 paras, 21 tables, 12 real 300-DPI charts, TOC & PAGE fields; **pending live dashboard screenshots (Sec 9) & Word TOC refresh** |
| Automated `pytest` suite | **PASS** | **18 / 18 passed** in `5.79s` (executed live during this audit) |
| Fresh-venv `pip install -r requirements.txt` | **UNVERIFIED** | Not re-run in a clean virtual environment during this audit |
| Cell-by-cell execution of `notebooks/01–05.ipynb` | **UNVERIFIED** | Valid notebook JSONs exist; not executed via `nbconvert --execute` during this audit |

---

## D. Critical Issues & Code Hygiene Findings

1. **P1 (Submission):** Live Streamlit Community Cloud public URL is not yet deployed or verified.
2. **P1 (Submission):** Actual browser screenshots of the 6 core dashboard views are missing from `Zippto_Night_Owl_Project_Report.docx` (Section 9) and `README.md`.
3. **P2 (Filter Consistency):** Hardcoded full-cohort prose constants appear inside:
   - `src/bonus_analysis.py` (`"₹70.23 fixed store cost"`, `"+36.57% (Wk 9) to −0.03% (Wk 16)"`, `"~78.6% of all 42,000 users"`)
   - `dashboard/views/experiment_analysis.py` (`"+14.85%"`, `"−0.03% in Week 16"`, `"p = 0.377"`, `"−₹24.57/order"`)
4. **P2 (Maintainability):** `sql/01_data_cleaning.sql` and `sql/03_unit_economics.sql` embed `0.22`, `7.0`, and `2300.0` as SQL literals instead of reading dynamically from `cost_sheet.json`.
5. **P2 (Unused Declared Dependencies):** `statsmodels` and `scikit-learn` are listed in `requirements.txt` and mentioned in `README.md` / `Zippto_Night_Owl_Project_Report.docx` Table 2, yet neither is imported anywhere in `src/` or `dashboard/`.
6. **P3 (Dead / Legacy Code):**
   - `src/feature_engineering.py` — 0 imports across the entire codebase.
   - `dashboard/components.py::get_ask_data_connection()` — unused legacy helper.
   - `src/bonus_analysis.py::run_safe_query_on_aggregates()` — unused legacy helper.
   - `src/visualizations.py` — used only by notebooks `04` and `05`, not by `dashboard/` (minor duplication with `dashboard/theme.py`).

---

## E. Prioritized Recommended Fixes

| Priority | File / Component | Problem | Recommended Correction | Verification |
|---|---|---|---|---|
| **P1** | Streamlit Community Cloud | No verified public URL | Deploy `theakashsp/Zippto-night-owl-data-analytics` (`main`, `dashboard/app.py`) at `share.streamlit.io`; add live URL to `README.md` | Open public URL in incognito (no login) |
| **P1** | `Zippto_Night_Owl_Project_Report.docx` Sec 9 & `README.md` | Pending live dashboard screenshots | Capture 6 real screenshots from live URL and insert into Section 9 + `README.md` | Inspect updated DOCX & GitHub README |
| **P2** | `src/bonus_analysis.py` (`_interp_*`) | Hardcoded prose metrics when filtered | Compute store cost/ord, novelty first/last wk, and user share dynamically from `df` / `summary` | Run `pytest` + test City-filtered Ask the Data |
| **P2** | `dashboard/views/experiment_analysis.py` | Bottom callout hardcodes full-cohort text | Compute callout metrics dynamically from `exp_metrics` / `piv` (and clearly label full-cohort vs filtered) | Test City/Week filter in `AppTest` |
| **P2** | `requirements.txt`, `README.md`, DOCX Table 2 | `statsmodels` & `scikit-learn` unused | Remove unused deps from `requirements.txt` (or use `statsmodels` for OLS) and align docs | Clean-venv install + `pytest` |
| **P2** | `sql/01_data_cleaning.sql` & `src/data_cleaning.py` | Cost literals `0.22`, `7.0`, `2300.0` hardcoded | Inject cost parameters from `load_cost_sheet()` via SQL template/params | Re-run `run_pipeline.py` & confirm `0.00` diff |
| **P2** | `notebooks/01–05.ipynb` | Execution outputs unverified | Execute via `jupyter nbconvert --execute` | Verify zero cell errors |
| **P3** | `src/feature_engineering.py`, `get_ask_data_connection`, `run_safe_query_on_aggregates` | Unused dead helpers | Remove or document explicitly as reusable reference helpers | Re-run `pytest` & `AppTest` |

---

## F. Final Submission Checklist

- [x] GitHub public repository synced (`77d40bb`), zero raw PII committed
- [x] M1–M4 calculations independently verified (`0.00` discrepancy)
- [x] 14/14 pipeline validation assertions & 18/18 `pytest` tests passing
- [x] Local 7-view Streamlit dashboard functional (`exc=0`, dark sidebar contrast fixed)
- [x] `cfo_memo.pdf` verified 1 page + `.docx` reports generated and XML-validated
- [x] 20-minute walkthrough guide (`reports/walkthrough_guide.md`) ready
- [ ] **Deploy live public Streamlit Community Cloud URL & verify incognito access**
- [ ] **Capture real dashboard screenshots into `Zippto_Night_Owl_Project_Report.docx` Section 9 & `README.md`**
- [ ] **Open `Zippto_Night_Owl_Project_Report.docx` in Word once to update TOC page numbers & verify `CFO_Recommendation_Memo.docx` 1-page print fit**
- [ ] *(Optional P2/P3)* Resolve hardcoded prose callouts, unused deps (`statsmodels`/`scikit-learn`), and dead helper cleanup
