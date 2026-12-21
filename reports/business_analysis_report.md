# Business Analysis Report — Zippto Night Owl

**Scope:** 16 weeks total (3 Aug–22 Nov 2026 IST). Launch of midnight–4 AM delivery: **28 Sep 2026 00:00 IST** (Week 9).  
**Executable SQL:** [sql/02_business_questions.sql](../sql/02_business_questions.sql) & [sql/03_unit_economics.sql](../sql/03_unit_economics.sql).

## 1. Mandatory 12 Business Questions — Final Answer Table

| Q.No | Business Question | Final Answer | SQL Query Reference | Business Interpretation |
|---:|---|---|---|---|
| **1** | Delivered orders after cleaning (all 16 weeks) | **316,981** orders | `sql/02_business_questions.sql` (Q1) | Excludes 3,702 duplicate rows, 900 unique test orders, 10,005 refund rows, and 8,661 cancelled orders. |
| **2** | Net GMV by city since launch (ranked) | **1. Bengaluru:** ₹3,21,23,771.74<br>**2. Mumbai:** ₹2,91,64,027.49<br>**3. Gurugram:** ₹1,70,17,372.66<br>**4. Hyderabad:** ₹1,68,15,852.52 | `sql/02_business_questions.sql` (Q2) | Total post-launch Net GMV is ₹9.51 Cr. Bengaluru + Mumbai account for **64.4%** of post-launch Net GMV. |
| **3** | Share of post-launch delivered orders at night | **16.89%** (29,343 / 173,726) | `sql/02_business_questions.sql` (Q3) | Nearly 1 in 6 post-launch orders occurs between 00:00 and 04:00 IST. |
| **4** | Average order value (AOV) — Night vs Day | **Night:** ₹475.08<br>**Day:** ₹575.30 | `sql/02_business_questions.sql` (Q4) | Night baskets are **₹100.22 smaller (−17.4%)**, compressing gross margin per order by ~₹22 before fees. |
| **5** | On-time delivery % (`delivered ≤ promised`) | **Night:** 80.31% (avg 12.51 min)<br>**Day:** 66.58% (avg 9.12 min) | `sql/02_business_questions.sql` (Q5) | Night beats day SLA by **+13.73 pp**, driven by lighter traffic and wider promised SLA windows at night (15 min vs 10 min mix). |
| **6** | Contribution margin per order (Night vs Day)* | **Night:** **−₹24.36**<br>**Day:** **+₹94.88** | `sql/02_business_questions.sql` (Q6) | Night loses ₹119.24/order relative to day due to ₹58 rider cost, ₹70.23 fixed store cost, lower AOV, and ₹0 fees for free-delivery users. |
| **7** | City with most negative CM per night order | **Hyderabad** (**−₹54.67 / order**, −₹2,76,700 total) | `sql/02_business_questions.sql` (Q7) | Gurugram is nearly tied (**−₹53.49 / order**); both average ~23 orders/store-night vs ~49–51 needed to break even. |
| **8** | Night repeat rate (≥2 night orders since launch) | **85.72%** (7,687 / 8,968 night buyers) | `sql/02_business_questions.sql` (Q8) | High repeat rate among night adopters — but ~78.6% of all 42,000 users never placed a single night order. |
| **9** | Refund rate (Refunded GMV / GMV × 100) | **Night:** 2.72% (4.62% of orders)<br>**Day:** 1.81% (2.99% of orders) | `sql/02_business_questions.sql` (Q9) | Night GMV refund rate is **1.5× higher** than day, adding margin drag when linked to parent orders. |
| **10** | Duplicate order rows removed | **3,702** duplicate rows | `sql/02_business_questions.sql` (Q10) | 3,461 delivered, 123 refund, 101 cancelled, 17 test — caught via `order_id` dedup (not full-row dedup). |
| **11** | Raw rows with UTC timestamps | **102,224** rows (30.04%) | `sql/02_business_questions.sql` (Q11) | Every `legacy_pos` record uses ISO UTC (`...Z`), converted to IST (+05:30) once. |
| **12** | Experiment: night orders/user & % lift | **free_delivery:** 0.7467 (15,754 / 21,098)<br>**control:** 0.6501 (13,589 / 20,902)<br>**Lift:** **+14.85%** | `sql/02_business_questions.sql` (Q12) | Overall 8-week lift is +14.85% — **but masks a severe novelty decay** from +36.57% (Wk 9) to −0.03% (Wk 16). |

*\*Primary refund treatment:* `Net revenue = 22% × (GMV − refunded_GMV − discount) + delivery_fee`. See sensitivity check in Section 2.

## 2. Unit Economics & Refund Sensitivity Analysis

**Cost inputs (from `cost_sheet.json` & `cost_rider_by_hour.csv`):**
- Gross margin on goods: **22%**
- Packaging cost: **₹7 / order**
- Night store fixed cost: **₹2,300 / night-enabled store / night** (16 stores × 56 nights = **896 store-nights** = **₹20,60,800** total; **0 zero-order store-nights** in this period, but spine-enforced in SQL).
- Rider cost: **₹58/order** (00:00–03:59), **₹42/order** (04:00–05:59 & 22:00–23:59), **₹34/order** (06:00–21:59).

### Night vs Day P&L (Weeks 9–16)

| Metric | Night (00:00–04:00 IST) | Day (06:00–24:00 IST) |
|---|---:|---:|
| Delivered Orders | 29,343 | 144,383 |
| Gross GMV | ₹1,39,40,154 | ₹8,30,63,651 |
| Refunded GMV | ₹3,78,998 | ₹15,03,783 |
| Net GMV | ₹1,35,61,156 | ₹8,15,59,868 |
| Discounts | ₹3,18,079 | ₹16,93,107 |
| Delivery Fees Collected | ₹3,39,725 (₹11.58/ord) | ₹21,65,745 (₹15.00/ord) |
| Net Revenue (Primary) | ₹32,53,202 (₹110.87/ord) | ₹1,97,36,433 (₹136.69/ord) |
| Rider Cost | ₹17,01,894 (₹58.00/ord) | ₹50,26,270 (₹34.81/ord) |
| Packaging Cost | ₹2,05,401 (₹7.00/ord) | ₹10,10,681 (₹7.00/ord) |
| Night Store Fixed Cost | ₹20,60,800 (₹70.23/ord) | ₹0 |
| **Total Operating Cost** | **₹39,68,095** | **₹60,36,951** |
| **Total Contribution Margin** | **−₹7,14,893** | **+₹1,36,99,482** |
| **CM / Order (Primary)** | **−₹24.36** | **+₹94.88** |
| *Sensitivity A: Pre-refund formula* | *−₹21.52* | *+₹97.17* |
| *Sensitivity B: 100% refund write-off* | *−₹34.44* | *+₹86.76* |

## 3. City-Wise Night Profitability & Paid-Fee Split

| City | Night Orders | Orders / Store-Night | Breakeven Orders / Store-Night | Blended CM / Order | Control CM / Order (₹25 fee) | Free-Delivery CM / Order (₹0 fee) | Total Night Loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hyderabad** | 5,061 | 22.59 | 48.8 | **−₹54.67** | −₹40.42 | −₹67.59 | −₹2,76,700 |
| **Gurugram** | 5,239 | 23.39 | 51.3 | **−₹53.49** | −₹40.16 | −₹64.62 | −₹2,80,222 |
| **Mumbai** | 8,973 | 40.06 | 51.0 | **−₹12.34** | **+₹1.33** | −₹23.67 | −₹1,10,718 |
| **Bengaluru** | 10,070 | 44.96 | 49.5 | **−₹4.69** | **+₹7.57** | −₹15.56 | −₹47,253 |

> **Core business takeaway:** Under the ₹25 paid delivery fee (`control` arm), **both Bengaluru (+₹7.57/order) and Mumbai (+₹1.33/order) are already contribution-margin positive at night!** Hyderabad and Gurugram lose ~₹40/order even with the ₹25 fee because their fixed store cost (~₹98–₹102/order) is nearly double Bengaluru/Mumbai's (~₹51–₹58/order).

## 4. Hourly Performance (Night Window)

All four night hours lose money on a blended basis, hovering tightly between **−₹24.17/order** (00:00–00:59, 12,281 orders) and **−₹25.10/order** (03:00–03:59, 2,963 orders). Volume collapses sharply after 02:00 IST — 00:00–02:00 accounts for **71.8%** of all night orders (21,077 / 29,343), whereas 03:00–04:00 is only **10.1%** (2,963 orders) with the highest refund rate (**3.26%**).

## 5. Bonus Insights

- **Bonus A (Daytime Spillover):** Night users placed **3.439** post-launch day orders vs **3.437** for non-night users (`p = 0.960`). Pre-launch baseline (`3.454` vs `3.399`, `p = 0.130`), Difference-in-Differences (`−0.053`, `p = 0.089`), and the randomized experiment arm (`3.454` vs `3.421`, `p = 0.275`) all confirm **no statistically significant daytime spillover**.
- **Bonus B (4-Week Forecast):** An OLS linear trend + day-of-week model trained on Days 1–42 achieved **MAE = 23.60**, **MAPE = 4.61%** on Days 43–56, forecasting **13,433 night orders** (~479.7/night, slope −1.05 orders/day) over the next 28 days vs 14,280 in the prior 28 days. Notably, a simple lag-7 seasonal naive baseline achieved lower MAE (**17.21**) because novelty decay flattened in the final two weeks.
