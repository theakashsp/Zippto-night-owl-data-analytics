# Zippto Night Owl — Midnight Delivery Analytics & Experimentation

![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL%20Analytics-FFF000?logo=duckdb&logoColor=black)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Interactive%20Charts-3F4F75?logo=plotly&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-18%20Passed-16A34A?logo=pytest&logoColor=white)
![License](https://img.shields.io/github/license/theakashsp/Zippto-night-owl-data-analytics)
[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-Streamlit%20Cloud-FF4B4B?logo=streamlit&logoColor=white)](https://zippto-night-owl-data-analytics-ckewphgwtgazjednyaig8p.streamlit.app/)

> **India AI Open — Round 2 | Data Analyst (Gen AI) Submission**  
> A production-grade analytics engineering, unit economics, and A/B experimentation project evaluating whether Zippto's midnight-to-4 AM grocery delivery service should be continued, modified, or discontinued.

**Live Dashboard:** [zippto-night-owl-data-analytics-ckewphgwtgazjednyaig8p.streamlit.app](https://zippto-night-owl-data-analytics-ckewphgwtgazjednyaig8p.streamlit.app/)  
**Repository:** [github.com/theakashsp/Zippto-night-owl-data-analytics](https://github.com/theakashsp/Zippto-night-owl-data-analytics)

---

## Table of Contents

1. [Business Problem](#1-business-problem)
2. [Executive Headline Findings](#2-executive-headline-findings-verified-from-raw-data)
3. [Dataset Description](#3-dataset-description)
4. [Technology Stack](#4-technology-stack)
5. [Project Architecture](#5-project-architecture)
6. [Folder Structure](#6-folder-structure)
7. [Data-Quality Summary](#7-data-quality-summary)
8. [All 12 Mandatory Business Questions](#8-all-12-mandatory-business-questions)
9. [Unit Economics & Experiment Methodology](#9-unit-economics--experiment-methodology)
10. [Dashboard Features](#10-dashboard-features)
11. [Local Setup & Execution](#11-local-setup--execution)
12. [Deploying to Streamlit Community Cloud](#12-deploying-to-streamlit-community-cloud)
13. [Limitations & Future Improvements](#13-limitations--future-improvements)
14. [License](#14-license)

---

## 1. Business Problem

Zippto, a 10-minute grocery delivery platform, launched **Night Owl** (00:00–04:00 IST delivery) across four Indian cities (**Bengaluru, Mumbai, Gurugram, Hyderabad**) on **28 September 2026** (Week 9 of a 16-week dataset). Simultaneously, Zippto ran a randomized **free-delivery experiment** waiving the ₹25 night delivery fee for half of all 42,000 users.

- **The CFO's concern:** Night deliveries are losing money due to ₹58/order rider payouts and ₹2,300/store-night fixed dark-store costs.
- **The Growth team's argument:** Free delivery drives repeat ordering and builds long-term habits.

**Project objectives:** Clean 340K+ messy raw records, answer all 12 mandatory business questions via executable DuckDB SQL, quantify true unit economics (including refund attribution and full store-night cost spines), evaluate the A/B experiment with customer-level statistical inference, build a public-ready interactive Streamlit dashboard, and deliver a one-page CFO recommendation.

---

## 2. Executive Headline Findings (Verified from Raw Data)

| Finding | Verified Metric | Implication |
|---|---|---|
| **Overall Night CM / Order** | **−₹24.36** (total **−₹7.15 L** over 8 weeks) vs Day **+₹94.88** | Blanket night ops lose money primarily due to ₹58 rider pay, ₹70.23 fixed store cost, and ₹0 fee subsidies. |
| **Paid-Fee City Split (Control, ₹25)** | **Bengaluru +₹7.57**, **Mumbai +₹1.33**, Gurugram −₹40.16, Hyderabad −₹40.42 | Two cities are **already profitable** when customers pay the ₹25 night fee! |
| **Free-Delivery Experiment** | Pooled lift **+14.85%** (0.7467 vs 0.6501, *p* < 0.0001) | Masks severe **novelty decay**: **+36.57% (Wk 9) → −0.03% (Wk 16)** (*slope = −4.26 pp/wk, p = 0.002*). |
| **Conversion Rate Lift** | 21.53% vs 21.18% (+0.35 pp, *p* = 0.377) | Not statistically significant — subsidy failed to acquire durable new night users. |
| **Daytime Spillover (Bonus A)** | 3.439 vs 3.437 day orders (*p* = 0.960) | No evidence that night buyers order more during the day. |
| **Recommendation** | **MODIFY & FOCUS** | End blanket free delivery; keep Bengaluru & Mumbai on paid ₹25 fees; consolidate/pilot-pause Hyderabad & Gurugram night hubs. |

---

## 3. Dataset Description

Extracted locally to `data/raw/` (raw customer-level files are git-ignored; compact anonymized aggregates ship in `data/processed/agg_*`):

- `orders.csv`: **340,249** raw rows over 16 weeks (3 Aug–22 Nov 2026 IST), including duplicates, mixed UTC/IST timestamps, 13 city spelling variants, `-R` negative refund rows, and QA test orders.
- `customers.csv`: **42,000** unique customers across 4 canonical cities.
- `stores.csv`: **28** stores (7 per city: 4 `night_enabled=True` → **16 night stores total**).
- `riders.csv`: **240** riders.
- `experiment_assignment.csv`: **42,000** customer-level assignments (`free_delivery` = 21,098, `control` = 20,902; all `2026-09-28`).
- `cost_sheet.json`: 22% gross margin on goods, ₹7/order packaging, ₹2,300/night-enabled store/night.
- `cost_rider_by_hour.csv`: ₹58/order (00–03), ₹42/order (04–05 & 22–23), ₹34/order (06–21).

---

## 4. Technology Stack

| Layer | Technology | Why Selected |
|---|---|---|
| Data Processing | Python 3.11, Pandas, NumPy, PyArrow | Fast typed dataframes, Parquet compression, clean orchestration |
| SQL Analytics | DuckDB | Zero-server analytical engine supporting CTEs, window functions, `generate_series`, and exact SQL–Python reconciliation |
| Statistics & Forecasting | SciPy, NumPy | SRM chi-square checks, two-proportion z-test, Welch t-test, customer-cluster bootstrap CIs, OLS trend + day-of-week forecast |
| Dashboard & Reports | Streamlit, Plotly, ReportLab | Interactive 7-view BI app, heatmaps, filters, CSV & Executive Summary PDF exports, zero-login Streamlit Cloud hosting |
| Quality & Testing | Pytest, Python logging, python-dotenv | Automated unit, cleaning, and SQL-reconciliation checks with zero hardcoded paths |

---

## 5. Project Architecture

```mermaid
flowchart LR
    A["Raw Dataset<br/>data/raw/*.csv, json"] --> B["SQL Cleaning Pipeline<br/>sql/01_data_cleaning.sql"]
    B --> C["DuckDB Warehouse<br/>orders_clean, refunds_clean,<br/>night_store_spine"]
    C --> D["Data Validation<br/>14 Assertions"]
    C --> E["SQL Business Qs (Q1-Q12)<br/>& Unit Economics"]
    C --> F["Customer-Level A/B Analysis<br/>Bootstrap & Novelty"]
    C --> G["Bonus: Spillover &<br/>28-Day Forecast"]
    E & F & G --> H["Compact Aggregates<br/>agg_*.parquet / summary_metrics.json"]
    H --> I["Streamlit + Plotly Dashboard<br/>dashboard/app.py"]
    H --> J["Reports, CFO Memo &<br/>AI Judgment Docs"]
```

### Data Cleaning Workflow

```mermaid
flowchart TD
    R["340,249 Raw Rows"] --> T["Parse UTC (legacy_pos, ...Z)<br/>to IST (+05:30) Once"]
    T --> C["Normalize 13 City Variants<br/>to 4 Canonical Cities"]
    C --> D["Deduplicate by order_id<br/>via ROW_NUMBER() (-3,702 rows)"]
    D --> S{"Split by Status & is_test"}
    S -->|is_test = True| X1["Exclude 900 QA Test Orders"]
    S -->|CANCELLED| X2["Retain 8,661 in base_orders_clean"]
    S -->|REFUNDED '-R'| REF["10,005 Unique Refunds<br/>Link to Parent order_id"]
    S -->|DELIVERED| DEL["316,981 Clean Delivered Orders"]
    REF --> DEL
    DEL --> SP["CROSS JOIN 16 Night Stores x 56 Nights<br/>= 896 Store-Nights Spine"]
```

### Experiment Analysis Workflow

```mermaid
flowchart LR
    U["42,000 Assigned Users<br/>(All in Denominator)"] --> SRM["SRM & Balance Checks<br/>City, Tenure, Pre-Launch Activity"]
    SRM --> M["Customer-Level Aggregation<br/>Conversion, Frequency, AOV, CM"]
    M --> INF["Inference Respecting Clustering<br/>z-test, Welch t, Cluster Bootstrap CIs"]
    INF --> NOV["Weekly Novelty Decay<br/>Weeks 9-16 Regression"]
```

---

## 6. Folder Structure

```text
zippto-night-owl-data-analytics/
├── data/
│   ├── raw/                     # Local-only raw files (git-ignored)
│   ├── processed/               # Compact aggregates (agg_*, summary_metrics.json)
│   └── README.md
├── notebooks/
│   ├── 01_data_understanding.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_exploratory_data_analysis.ipynb
│   ├── 04_unit_economics.ipynb
│   └── 05_experiment_analysis.ipynb
├── src/
│   ├── config.py                # Centralized paths, constants, cost loader
│   ├── data_loader.py           # DuckDB & raw file loaders
│   ├── data_cleaning.py         # Cleaning helpers & audit table generator
│   ├── data_validation.py       # 14 automated data-quality assertions
│   ├── feature_engineering.py   # Calendar, night/day & customer features
│   ├── unit_economics.py        # Cost sheet & sensitivity engine
│   ├── experiment_analysis.py   # SRM, z-test, cluster bootstrap, novelty
│   ├── business_metrics.py      # Executable Q1-Q12 answers
│   ├── bonus_analysis.py        # Bonus A spillover, Bonus B forecast, Bonus C Q&A
│   ├── visualizations.py        # Corporate Plotly chart builders
│   └── run_pipeline.py          # End-to-end orchestrator
├── sql/
│   ├── 01_data_cleaning.sql
│   ├── 02_business_questions.sql
│   ├── 03_unit_economics.sql
│   └── 04_experiment_analysis.sql
├── dashboard/
│   ├── app.py                   # Streamlit entry point (7-page SaaS BI app)
│   ├── theme.py                 # Centralized design system & Plotly theme
│   ├── navigation.py            # Dark-navy sidebar branding & navigation
│   ├── components.py            # KPI cards, badges, filters & loaders
│   ├── features/
│   │   ├── night_simulator.py   # CFO Night Operations Simulator
│   │   ├── profitability_heatmap.py # City x Hour CM heatmap
│   │   ├── insight_engine.py    # 5-category automated insight engine
│   │   ├── data_quality_center.py # Trust center & cleaning funnel
│   │   └── report_exports.py    # CSV & Executive Summary PDF exports
│   └── views/
│       ├── executive_overview.py
│       ├── night_day_analysis.py
│       ├── city_performance.py
│       ├── experiment_analysis.py
│       ├── bonus_intelligence.py
│       ├── ask_the_data.py
│       └── methodology_quality.py
├── reports/
│   ├── data_quality_report.md
│   ├── business_analysis_report.md
│   ├── experiment_report.md
│   ├── ai_judgment.md
│   ├── cfo_memo.md
│   ├── cfo_memo.pdf             # Polished ONE-PAGE executive CFO memo
│   └── walkthrough_guide.md     # 20-minute AI walkthrough & Q&A prep
├── tests/
│   ├── test_data_cleaning.py
│   ├── test_business_metrics.py
│   ├── test_unit_economics.py
│   └── test_experiment_analysis.py
├── outputs/
├── .gitignore
├── README.md
├── requirements.txt
├── runtime.txt
└── LICENSE
```

---

## 7. Data-Quality Summary

Full audit table: [reports/data_quality_report.md](reports/data_quality_report.md).

- **Duplicates removed:** **3,702** (by `order_id`; exact full-row dedup would have missed 2,569 pairs where `source_system` or `city` differed).
- **UTC rows converted:** **102,224** (`legacy_pos`, `...Z`) → IST (+05:30) once.
- **City variants normalized:** **102,359** rows across 13 strings → 4 canonical cities.
- **QA test rows excluded:** **917** raw (**900** unique).
- **Refunds linked safely:** **10,005** unique `-R` rows linked to parent `DELIVERED` `order_id` (**0 orphans**, exact **₹3,374,553.45** conserved) so +6h refund timestamps never misclassify night refunds as day.
- **Final clean delivered orders:** **316,981** across 16 weeks (**173,726** post-launch; **29,343** night orders).

---

## 8. All 12 Mandatory Business Questions

Full answer table with SQL mappings: [reports/business_analysis_report.md](reports/business_analysis_report.md) and [sql/02_business_questions.sql](sql/02_business_questions.sql).

| Q.No | Question | Final Answer |
|---:|---|---|
| 1 | Delivered orders after cleaning (16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | 1. **Bengaluru** ₹3.21 Cr, 2. **Mumbai** ₹2.92 Cr, 3. **Gurugram** ₹1.70 Cr, 4. **Hyderabad** ₹1.68 Cr |
| 3 | Night order share since launch (%) | **16.89%** (29,343 / 173,726) |
| 4 | AOV (Night vs Day) | Night **₹475.08** \| Day **₹575.30** |
| 5 | On-time % (Night vs Day) | Night **80.31%** \| Day **66.58%** |
| 6 | Contribution margin / order (Night vs Day) | Night **−₹24.36** \| Day **+₹94.88** |
| 7 | City with most negative night CM / order | **Hyderabad** (**−₹54.67 / order**) |
| 8 | Night repeat rate (≥2 night orders) | **85.72%** (7,687 / 8,968) |
| 9 | Refund rate (Refunded GMV / GMV) | Night **2.72%** \| Day **1.81%** |
| 10 | Duplicate order rows removed | **3,702** |
| 11 | Raw rows with UTC timestamps | **102,224** |
| 12 | Experiment orders/user & % lift | Treatment **0.7467** \| Control **0.6501** \| Lift **+14.85%** |

---

## 9. Unit Economics & Experiment Methodology

- **Refund treatment:** Primary Net Revenue = `22% × (GMV − refunded_GMV − discount) + delivery_fee` (refund-adjusted goods margin). Sensitivities reported side by side: pre-refund literal formula (**−₹21.52/order**) and 100% refund write-off (**−₹34.44/order**).
- **Fixed store-night spine:** `CROSS JOIN` of all 16 night-enabled stores × 56 post-launch nights = **896 store-nights** (**₹20,60,800** total; 0 zero-order store-nights in this period, but spine guarantees zero-order nights are always charged).
- **Statistical inference:** Customer is the randomization unit throughout — two-proportion z-test (conversion), Welch t-test + customer bootstrap (orders/user, CM/user), customer-cluster ratio bootstrap (AOV, CM/order), and OLS linear decay regression across Weeks 9–16.

Reports & Guides: [reports/experiment_report.md](reports/experiment_report.md) | [reports/cfo_memo.md](reports/cfo_memo.md) | [reports/cfo_memo.pdf](reports/cfo_memo.pdf) | [reports/ai_judgment.md](reports/ai_judgment.md) | [reports/walkthrough_guide.md](reports/walkthrough_guide.md).

---

## 10. Dashboard Features (`v2.0`)

Seven interactive pages styled with a centralized SaaS BI design system (`dashboard/theme.py`, dark-navy sidebar `#0F172A`, **global sidebar filters + Reset Filters**):

1. **Executive Overview (*Night Owl Intelligence*)** — 9 KPI cards, dynamic strategic verdict, daily/weekly trends, margin & cost breakdown, automated 5-category **Executive Insight Engine**, refund sensitivity expander.
2. **Night vs Day Analysis** — comparison cards, 9-band quick hour-band selector, Day × Hour order heatmap, hourly CM/GMV/SLA charts, refund comparison, store-night utilization.
3. **City Performance** — 4 city cards, explicit distinction between **worst CM/order (Hyderabad −₹54.67)** and **largest total loss (Gurugram −₹2,80,221.90)**, **City × Night Hour (00:00–03:00) CM Heatmap**, City Performance Matrix, weekly city trends.
4. **Experiment Analysis (*Free Delivery Experiment*)** — treatment vs control cards, explicit significance badges, 95% CI forest plot, weekly novelty decay curve, SRM balance checks.
5. **Bonus Intelligence** — interactive CFO **Night Operations Simulator**, 4-week OLS demand forecast (95% PI), Daytime Spillover (DiD), and downloadable **CSV + Executive Summary PDF** reports.
6. **Ask the Data** — chat-style interface backed strictly by **15 validated, single-statement read-only SQL templates**, category filters, SQL viewer, dynamic business interpretation, per-result CSV download, and explicit `unsupported` / `blocked` handling.
7. **Methodology & Data Quality (*Trust Center*)** — explicit DQ score formula (`100 × 14/14 = 100.0%`), cleaning funnel, 14 automated assertions, full audit table, Q1–Q12 exports, and cost-sheet definitions.

---

## 11. Local Setup & Execution

```bash
# 1. Clone the repository
git clone https://github.com/theakashsp/Zippto-night-owl-data-analytics.git
cd Zippto-night-owl-data-analytics

# 2. Install dependencies
pip install -r requirements.txt

# 3. Extract dataset ZIP into data/raw/ (only required to re-run the raw pipeline)

# 4. Run end-to-end DuckDB cleaning, validation, SQL, stats & aggregate export
python src/run_pipeline.py

# 5. Run automated unit & reconciliation tests
python -m pytest -v

# 6. Launch the interactive Streamlit dashboard
streamlit run dashboard/app.py
```

---

## 12. Live Deployment (Streamlit Community Cloud)

- **Live Public URL:** [zippto-night-owl-data-analytics-ckewphgwtgazjednyaig8p.streamlit.app](https://zippto-night-owl-data-analytics-ckewphgwtgazjednyaig8p.streamlit.app/) (public, no login required; verified `HTTP 200` session handshake).
- **Deployment settings used on [share.streamlit.io](https://share.streamlit.io):**
  - Repository: `theakashsp/Zippto-night-owl-data-analytics`
  - Branch: `main`
  - Main file path: `dashboard/app.py`
  - Compact anonymized aggregate artifacts under `data/processed/agg_*` and `summary_metrics.json` (**never** raw `data/raw/*.csv` or `*.zip`).

---

## 13. Limitations & Future Improvements

- **Fee-elasticity gap:** The A/B test compares ₹0 vs ₹25 fees; intermediate fees (e.g., ₹10–₹15 or free above ₹699) require a follow-up test.
- **Store consolidation SLA risk:** Consolidating Hyderabad/Gurugram from 4 → 2 night hubs requires a live pilot to confirm 10–15 min SLA compliance.
- **Forecast baseline:** OLS trend + day-of-week captured 4.61% MAPE, though a simple lag-7 naive baseline achieved lower MAE (17.21 vs 23.60); future iterations can incorporate regime-change dummies or exponential smoothing after novelty stabilizes.
- **Dashboard screenshots:** Add verified screenshots of the live deployed Streamlit pages under `outputs/` once deployed.

---

## 14. License

Licensed under the terms in [LICENSE](LICENSE).
