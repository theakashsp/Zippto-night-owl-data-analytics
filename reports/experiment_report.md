# A/B Experiment Analysis Report — Free Night Delivery

**Randomization unit:** Customer (`experiment_assignment.csv`, n = 42,000; all assigned `2026-09-28`).  
**Arms:** Treatment = `free_delivery` (₹0 night fee, n = 21,098) vs Control = `control` (₹25 night fee, n = 20,902). Day fee = ₹15 in both arms.  
**Period:** 8 weeks post-launch (Weeks 9–16, 28 Sep–22 Nov 2026 IST).  
**Executable SQL:** [sql/04_experiment_analysis.sql](../sql/04_experiment_analysis.sql).

## 1. Sample Ratio Mismatch (SRM) & Randomization Balance Checks

| Check | `free_delivery` | `control` | Statistic | p-value | Balanced? |
|---|---:|---:|---|---:|---|
| Assigned users (SRM 50/50) | 21,098 | 20,902 | χ² = 0.915 | 0.3389 | Yes |
| City distribution | 4 cities | 4 cities | χ² = 2.406 | 0.4925 | Yes |
| Signup tenure (days) | 253.62 | 256.57 | t = −2.618 | 0.0088 | Minor imbalance (~1.2%) |
| Pre-launch orders / user | 3.4076 | 3.4141 | t = −0.220 | 0.8257 | Yes |
| Pre-launch GMV / user (₹) | ₹1,961.78 | ₹1,972.91 | t = −0.622 | 0.5337 | Yes |

> **Interpretation:** No Sample Ratio Mismatch (`p = 0.339`), and city, pre-launch order frequency, and pre-launch GMV are tightly balanced. Signup tenure shows a statistically significant but practically tiny 2.95-day difference (1.2% of ~255 days), consistent with chance across multiple balance checks; because pre-launch activity is virtually identical (`3.408` vs `3.414`, `p = 0.826`), randomization is trustworthy.

## 2. Primary Hypothesis Tests (Customer-Level Inference)

All tests use **all 42,000 assigned users** in the denominator for conversion/frequency/CM-per-user and **customer-cluster bootstrap** (2,000 resamples) for ratio metrics (AOV, CM/order) so correlated repeat orders from the same customer are never treated as independent observations.

| Metric | Treatment (`free_delivery`) | Control (`control`) | Abs. Diff | Rel. Lift | 95% CI | p-value | Method |
|---|---:|---:|---:|---:|---|---:|---|
| Night Conversion Rate (%) | 21.53% | 21.18% | +0.35 pp | +1.67% | [−0.43, +1.14] pp | 0.3773 | Two-proportion z-test |
| Night Orders / Assigned User | 0.7467 | 0.6501 | +0.0966 | **+14.85%** | [+0.0675, +0.1257] | < 0.0001 | Customer bootstrap + Welch t |
| Night AOV (₹) | ₹475.54 | ₹474.54 | +₹0.99 | +0.21% | [−₹4.23, +₹5.92] | 0.6895 | Customer-cluster bootstrap |
| Night CM / Order (₹) | −₹35.74 | −₹11.17 | **−₹24.57** | −220.0% worse | [−₹26.19, −₹23.02] | < 0.0001 | Customer-cluster bootstrap |
| Night CM / Assigned User (₹) | −₹26.69 | −₹7.26 | **−₹19.43** | −267.5% worse | [−₹20.81, −₹18.11] | < 0.0001 | Customer bootstrap + Welch t |
| Night Variable CM / User (₹)* | ₹25.71 | ₹38.44 | **−₹12.73** | **−33.13%** | [−₹14.29, −₹11.11] | < 0.0001 | Customer bootstrap + Welch t |

*\*Variable CM before fixed night store costs.*

## 3. Novelty Effect — Weekly Lift Trajectory (Weeks 9–16)

| Week | Treatment Orders/User | Control Orders/User | Freq. Lift (%) | Treatment Conv (%) | Control Conv (%) | Conv. Lift (%) |
|---:|---:|---:|---:|---:|---:|---:|
| 9 | 0.1084 | 0.0794 | **+36.57%** | 8.57% | 6.61% | +29.68% |
| 10 | 0.1003 | 0.0789 | **+27.19%** | 8.14% | 6.75% | +20.71% |
| 11 | 0.0954 | 0.0851 | **+12.05%** | 7.67% | 7.09% | +8.24% |
| 12 | 0.0904 | 0.0790 | **+14.42%** | 7.48% | 6.75% | +10.95% |
| 13 | 0.0883 | 0.0801 | **+10.19%** | 7.31% | 6.78% | +7.80% |
| 14 | 0.0917 | 0.0815 | **+12.51%** | 7.54% | 6.89% | +9.46% |
| 15 | 0.0880 | 0.0819 | **+7.47%** | 7.19% | 6.77% | +6.21% |
| 16 | 0.0842 | 0.0843 | **−0.03%** | 6.92% | 7.17% | −3.38% |

**Linear trend test on weekly frequency lift:**
- **Slope:** **−4.26 percentage points / week**
- **R²:** **0.814**
- **p-value:** **0.0022**

## 4. Conclusion & Causal Boundaries

1. **Free delivery did NOT build durable habits.** It produced a massive launch spike (+36.6% in Week 9) that eroded steadily every week until vanishing completely in Week 16 (−0.03%).
2. **Conversion did not improve significantly** (+0.35 pp, `p = 0.377`) — the pooled +14.85% order lift came largely from temporary extra ordering by users who already ordered at night, not new customer acquisition.
3. **Unit economics deteriorated severely:** waiving the ₹25 delivery fee reduced variable CM per assigned user by **−33.13%** (`₹25.71` vs `₹38.44`) and deepened total loss by **−₹19.43/assigned user** over 8 weeks.
4. **Causal limitation:** The experiment measures the effect of waiving the ₹25 night fee vs charging ₹25 *given* that night delivery exists. It does **not** directly measure long-term (>8 week) brand effects, competitor switching, or the exact demand elasticity of intermediate fees (e.g., ₹10–₹15 or conditional free delivery above ₹600).
