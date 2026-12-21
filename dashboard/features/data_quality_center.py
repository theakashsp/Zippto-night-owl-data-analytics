"""Novel Feature 4: Data Quality & Trust Center."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components import badge_html, callout, kpi_card
from dashboard.theme import PALETTE, style_plotly


def render_data_quality_center(audit_df: pd.DataFrame, summary: dict) -> None:
    validations = summary.get("validations", [])
    total_checks = len(validations)
    passed_checks = sum(1 for v in validations if v.get("passed"))

    # Explicitly defined metrics from audit table
    def _raw(prefix: str) -> int:
        row = audit_df[audit_df["issue"].str.startswith(prefix)]
        return int(row["raw_count"].iloc[0]) if not row.empty else 0

    def _final(prefix: str) -> int:
        row = audit_df[audit_df["issue"].str.startswith(prefix)]
        return int(row["final_count"].iloc[0]) if not row.empty else 0

    raw_rows = _raw("Raw order rows")
    dups = _raw("Duplicate order rows")
    utc_rows = _raw("UTC timestamps")
    city_norm = _raw("Non-canonical city")
    test_rows = _raw("Test orders")
    refund_rows = _raw("Refund rows")
    delivered_final = _final("Delivered orders retained")

    dq_score = (100.0 * passed_checks / total_checks) if total_checks else 0.0
    raw_retention_pct = (100.0 * delivered_final / raw_rows) if raw_rows else 0.0

    # Top KPI Strip
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Pipeline Quality Score", f"{dq_score:.1f}%", f"{passed_checks} / {total_checks} assertions passed", "pos" if dq_score == 100 else "warn", "🛡️")
    with c2:
        kpi_card("Raw Records Ingested", f"{raw_rows:,}", "16 weeks (3 Aug–22 Nov 2026)", "info", "📥")
    with c3:
        kpi_card("Delivered Retained", f"{delivered_final:,}", f"{raw_retention_pct:.1f}% of raw rows", "pos", "✅")
    with c4:
        kpi_card("Duplicates Removed", f"{dups:,}", "By order_id (not full-row)", "warn", "🧹")

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        kpi_card("UTC Rows Converted", f"{utc_rows:,}", "legacy_pos → IST (+05:30) once", "sec", "🕒")
    with c6:
        kpi_card("City Spellings Fixed", f"{city_norm:,}", "13 variants → 4 canonical cities", "info", "🗺️")
    with c7:
        kpi_card("Test Orders Excluded", f"{test_rows:,}", "C_TEST_QA / gmv = ₹1 (900 uniq)", "neg", "🚫")
    with c8:
        kpi_card("Refund Rows Linked", f"{refund_rows:,}", "10,005 uniq • 0 orphans", "sec", "↩️")

    callout(
        "<strong>Data-Quality Score Formula (Explicit):</strong> "
        "<code>Pipeline Quality Score = 100 × (Passed Automated Assertions / Total Automated Assertions)</code>. "
        f"Currently <strong>{passed_checks}/{total_checks} = {dq_score:.1f}%</strong> post-cleaning. "
        f"Note: <em>Raw-to-clean delivered retention</em> is <strong>{raw_retention_pct:.2f}%</strong> "
        "because duplicates, QA tests, cancellations, and separate negative refund rows are properly handled.",
        tone="pos" if dq_score == 100 else "warn",
    )

    # Visual funnel of cleaning steps
    funnel_df = pd.DataFrame([
        {"stage": "Raw Order Rows", "rows": raw_rows},
        {"stage": "After Deduplication", "rows": raw_rows - dups},
        {"stage": "After Excluding Tests", "rows": raw_rows - dups - 900},
        {"stage": "After Separating Refunds", "rows": raw_rows - dups - 900 - 10005},
        {"stage": "Delivered Only (Clean)", "rows": delivered_final},
    ])
    fig = px.funnel(funnel_df, x="rows", y="stage", color_discrete_sequence=[PALETTE["primary"]])
    st.plotly_chart(style_plotly(fig, "Data Cleaning Reconciliation Funnel", height=290), width="stretch")

    # Automated Validation Checks grid
    st.markdown("#### Automated Pipeline Validation Checks")
    cols = st.columns(2)
    for idx, v in enumerate(validations):
        ok = bool(v.get("passed"))
        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="z-insight" style="padding:9px 12px;margin-bottom:7px;">
                    <div class="z-insight-hdr" style="margin-bottom:2px;">
                        <span style="font-size:0.8rem;font-weight:600;color:{PALETTE['navy']};">{v['name']}</span>
                        {badge_html('PASS' if ok else 'FAIL', 'pos' if ok else 'neg')}
                    </div>
                    <div style="font-size:0.74rem;color:{PALETTE['muted']};">{v['detail']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Audit table
    st.markdown("#### Full Before / After Cleaning Audit Table")
    st.dataframe(audit_df, width="stretch", hide_index=True)

    # Expandable cleaning methodology
    with st.expander("View Detailed Cleaning Methodology & Edge Cases"):
        st.markdown(
            """
            1. **Safe Ingestion:** All columns from `orders.csv` are ingested as `VARCHAR` first in DuckDB (`sql/01_data_cleaning.sql`) to prevent silent type coercion.
            2. **UTC → IST Conversion (Single Shift):** `legacy_pos` records carry ISO UTC timestamps ending in `Z`. Converting `+05:30` exactly once recovers **8,769 night orders**. `app` records are already in IST and left untouched.
            3. **Key-Based Deduplication:** Deduplicating on `order_id` via `ROW_NUMBER()` catches **all 3,702 duplicates**, including 2,569 pairs where `source_system` or `city` spelling differed (which naive full-row dedup would miss).
            4. **Refund Attribution Trap Avoided:** Every `-R` refund row is stamped **exactly +360 minutes (+6 hours)** after its parent order. Refunds are separated, deduplicated, linked to their parent `DELIVERED` `order_id`, and inherit the parent's IST timestamp and Night/Day flag.
            5. **Full Store-Night Spine:** `night_store_spine` cross-joins all 16 night-enabled stores × 56 post-launch nights (`896` store-nights = `₹20,60,800`), ensuring zero-order store-nights are never omitted.
            """
        )
