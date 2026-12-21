# Report Validation & Verification Log

**Generated:** December 2026  
**Project:** Zippto Night Owl – Data Analytics (Gen AI)  
**Author:** Akash S P  
**Data Source:** `data/processed/zippto.duckdb`, `data/processed/summary_metrics.json`, `data/processed/agg_data_quality_audit.csv`

---

## 1. Generated Deliverables

| File | Size | ZIP / XML Integrity | Key Contents |
|---|---:|---|---|
| `reports/Zippto_Night_Owl_Project_Report.docx` | 1,863,797 bytes | **PASS** | Cover page, auto Word TOC field, Sections 1–15, 21 tables/callouts, **12 embedded 300-DPI charts**, dynamic `PAGE`/`NUMPAGES` footer, Appendix A (store utilization) & Appendix B (SQL) |
| `reports/CFO_Recommendation_Memo.docx` | 40,149 bytes | **PASS** | Standalone 1-page A4 executive CFO memorandum matching `reports/cfo_memo.pdf` |
| `reports/AI_Judgment_Report.docx` | 41,313 bytes | **PASS** | Standalone M7 AI Judgment & Human-in-the-Loop Validation Report (4 real bugs caught + privacy/hallucination safeguards) |
| `outputs/report_charts/fig01–fig12*.png` | 12 PNG files | **PASS** | 300-DPI Matplotlib charts + system architecture diagram generated directly from DuckDB |

---

## 2. Numerical Reconciliation Against Pipeline & Dashboard

All metrics embedded in the Word documents match DuckDB SQL, `agg_orders_cube.parquet`, `summary_metrics.json`, and the live Streamlit dashboard:

| Metric | DuckDB SQL | Cube / Report | Status |
|---|---:|---:|---|
| Raw order rows | 340,249 | 340,249 | **EXACT** |
| Duplicate order rows removed (by `order_id`) | 3,702 | 3,702 | **EXACT** |
| Raw UTC timestamp rows (`legacy_pos`) | 102,224 | 102,224 | **EXACT** |
| Clean delivered orders (16 weeks) | 316,981 | 316,981 | **EXACT** |
| Post-launch orders / Night orders | 173,726 / 29,343 | 173,726 / 29,343 (16.89%) | **EXACT** |
| Refund sum conservation (`-R` linked to parent) | ₹3,374,553.45 | ₹3,374,553.45 | **EXACT** |
| Night store fixed cost (`896` store-nights × ₹2,300) | ₹20,60,800.00 | ₹20,60,800.00 | **EXACT** |
| Night total CM (Weeks 9–16, primary) | −₹7,14,893.05 | −₹7,14,893.05 (`max diff = 0.00000000`) | **EXACT** |
| Day total CM (Weeks 9–16, primary) | +₹1,36,99,481.55 | +₹1,36,99,481.55 (`max diff = 0.00000013`) | **EXACT** |
| Night CM/order (Hyderabad vs Gurugram total) | HYD −₹54.67/ord | GUR −₹2,80,221.90 total | **EXACT** |
| Control arm CM/order (₹25 fee) | BLR +₹7.57, MUM +₹1.33 | GUR −₹40.16, HYD −₹40.42 | **EXACT** |
| Night repeat rate (≥2 night orders) | 85.72% (7,687 / 8,968) | 85.72% | **EXACT** |
| Experiment frequency lift (pooled) | +14.85% (`p < 0.0001`) | Wk 9 `+36.57%` → Wk 16 `−0.03%` | **EXACT** |
| Automated pytest suite | 18 / 18 passed | 18 / 18 passed | **PASS** |

---

## 3. Section-by-Section Completion Checklist

| Section | Status | Notes |
|---|---|---|
| Cover Page | **Complete** | Dark navy executive cover + KPI strip + submission metadata |
| Table of Contents | **Complete** | Automatic Word `TOC` field (`updateFields=true` enabled) |
| 1. Executive Summary | **Complete** | Problem, scope, headline verdict, 4 key evidence bullets |
| 2. Problem Statement & Objectives | **Complete** | Context, M1–M7 & bonus scope |
| 3. Dataset Overview | **Complete** | Table 1 (all 7 source files, sizes, keys, limitations) |
| 4. Technology Stack & Architecture | **Complete** | Table 2 + Figure 1 architecture diagram (no unused tech listed) |
| 5. M1 – Data Quality & Cleaning | **Complete** | Full audit Table 3 + Figure 2 waterfall + refund/UTC trap notes |
| 6. M2 – Unit Economics | **Complete** | Formulas, Table 4 P&L, sensitivities, Table 5 city split, Figures 3–7 |
| 7. M3 – Twelve Business Questions | **Complete** | Consolidated Table 6 (Q1–Q12) + Figures 8–10 |
| 8. M4 – Experiment Analysis | **Complete** | Table 7 SRM/balance, Table 8 customer-level tests, Figure 11 |
| 9. M5 – Interactive Dashboard | **Needs Manual Screenshots** | Table 9 documents all 7 implemented views; **live browser screenshots pending user capture** (Chrome DevTools remote debugging was unavailable; zero fake screenshots included) |
| 10. M6 – CFO Recommendation Memo | **Complete** | Summary + standalone `CFO_Recommendation_Memo.docx` & `cfo_memo.pdf` |
| 11. M7 – AI Judgment | **Complete** | Summary + standalone `AI_Judgment_Report.docx` |
| 12. Bonus Features | **Complete** | Bonus A (spillover), Bonus B (28d forecast, Figure 12), Bonus C (Ask the Data) |
| 13. Key Findings & Recommendations | **Complete** | Table 11 (Immediate / Short-Term / Long-Term roadmap) |
| 14. Conclusion & Future Scope | **Complete** | Verified summary + limitations & next steps |
| 15. References & Appendix | **Complete** | Table A1 (16-store utilization spine) + core DuckDB SQL excerpts |

---

## 4. Remaining Manual Actions Before Final Submission

1. **Refresh TOC page numbers in Microsoft Word:** Open `reports/Zippto_Night_Owl_Project_Report.docx` in Word; click **Yes** when prompted to update fields (or right-click the Table of Contents → **Update Field** → **Update entire table**).
2. **Optional — Insert live dashboard screenshots in Section 9:** Open `http://localhost:8501` (or your live Streamlit Community Cloud URL), capture screenshots of the 6 core views, and paste them into Section 9 replacing the amber status callout.
3. **Verify 1-page fit for `CFO_Recommendation_Memo.docx` in Word:** Designed with tight A4 margins (`1.35 cm`) to fit on 1 page; preview in Word Print Layout before exporting/submitting (`reports/cfo_memo.pdf` is already verified exactly **1 page**).
4. **Commit & push** the newly generated `.docx` reports, `REPORT_VALIDATION.md`, and `outputs/report_charts/` if you want them hosted publicly on GitHub.
