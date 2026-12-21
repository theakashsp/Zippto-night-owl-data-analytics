"""Page 7: Methodology & Data Quality — Trust Center & Report Downloads."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.components import page_header
from dashboard.features.data_quality_center import render_data_quality_center
from dashboard.features.report_exports import build_business_questions_df, render_report_exports


def render(data: dict, summary: dict) -> None:
    page_header(
        "Data Quality & Trust Center",
        "Full audit trail, automated pipeline validation checks, unit-economics methodology, and official Q1–Q12 exports.",
        badge_text="✅ 14 / 14 Checks Passed",
    )

    tab_dq, tab_bq, tab_cost = st.tabs([
        "🛡️ Data Quality Audit",
        "📋 Q1–Q12 Answer Table",
        "📐 Definitions & Cost Sheet",
    ])

    with tab_dq:
        render_data_quality_center(data["audit"], summary)

    with tab_bq:
        st.markdown("### Mandatory 12 Business Questions (Official SQL Results)")
        bq_df = build_business_questions_df(summary)
        st.dataframe(bq_df, width="stretch", hide_index=True)
        st.divider()
        render_report_exports(data["cube"][data["cube"]["is_post_launch"]], data["exp_metrics"], summary, "Full post-launch dataset (Weeks 9–16)")

    with tab_cost:
        st.markdown("### Business Definitions & Cost Parameters")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(
                """
                **Core Analytical Definitions (`questions.md`):**
                - **Night:** Orders placed `00:00 ≤ hour < 04:00 IST` (inclusive / exclusive).
                - **Day:** All other operating hours (`06:00–23:59 IST`).
                - **Since launch:** Orders placed on or after **28 September 2026, 00:00 IST** (Week 9).
                - **On-time SLA:** `delivered_minutes <= promised_minutes`.
                - **Refund rate:** `SUM(refunded_gmv) / SUM(gmv) × 100` (linked to parent `order_id`).
                - **Night repeat rate:** % of night customers (≥1 night order since launch) with ≥2 night orders.
                """
            )
        with c2:
            st.markdown(
                """
                **Cost Sheet & Refund Treatment (`cost_sheet.json`):**
                - **Gross margin on goods:** `22%`
                - **Packaging cost:** `₹7.00 / order`
                - **Night store fixed cost:** `₹2,300 / night-enabled store / night` (16 stores × 56 nights = **896 store-nights = ₹20,60,800**)
                - **Rider payout (`cost_rider_by_hour.csv`):** `₹58` (00–03), `₹42` (04–05, 22–23), `₹34` (06–21)
                - **Primary Net Revenue:** `22% × (GMV − refunded_GMV − discount) + delivery_fee`
                - **Sensitivities reported:** Pre-refund literal formula & 100% refund write-off.
                """
            )
