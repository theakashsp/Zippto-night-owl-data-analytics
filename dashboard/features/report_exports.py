"""Novel Feature 5: Downloadable CSV & Executive Summary PDF Report Exports."""

from __future__ import annotations

import io
from typing import Optional

import pandas as pd
import streamlit as st

from dashboard.components import fmt_inr_exact


def build_business_questions_df(summary: dict) -> pd.DataFrame:
    """Compile the 12 mandatory business question answers into a clean exportable table."""
    bq = summary.get("business_questions", {})
    q2 = bq.get("q2_net_gmv_by_city", [])
    q2_txt = " | ".join(f"{r['city_rank']}. {r['city']}: ₹{r['net_gmv_inr']:,.2f}" for r in q2)
    q3 = bq.get("q3_night_share", {})
    q4 = {r["period"]: r["aov_inr"] for r in bq.get("q4_aov", [])}
    q5 = {r["period"]: r["on_time_pct"] for r in bq.get("q5_on_time", [])}
    q6 = {r["period"]: r["cm_per_order_inr"] for r in bq.get("q6_cm_per_order", [])}
    q7 = bq.get("q7_city_night_cm", [{}])[0]
    q8 = bq.get("q8_night_repeat_rate", {})
    q9 = {r["period"]: r["refund_rate_gmv_pct"] for r in bq.get("q9_refund_rate", [])}
    q12 = {r["experiment_group"]: r for r in bq.get("q12_experiment", [])}
    ft = q12.get("free_delivery", {})
    ct = q12.get("control", {})

    rows = [
        (1, "Delivered orders after cleaning (all 16 weeks)", f"{bq.get('q1_delivered_orders', 0):,}"),
        (2, "Net GMV by city since launch (ranked)", q2_txt),
        (3, "Night order share since launch (%)", f"{q3.get('night_share_pct', 0):.2f}% ({q3.get('night_orders', 0):,} / {q3.get('total_orders', 0):,})"),
        (4, "Average Order Value (Night vs Day)", f"Night: ₹{q4.get('Night', 0):,.2f} | Day: ₹{q4.get('Day', 0):,.2f}"),
        (5, "On-time delivery % (Night vs Day)", f"Night: {q5.get('Night', 0):.2f}% | Day: {q5.get('Day', 0):.2f}%"),
        (6, "Contribution margin / order (Night vs Day)", f"Night: {fmt_inr_exact(q6.get('Night', 0))} | Day: {fmt_inr_exact(q6.get('Day', 0))}"),
        (7, "City with most negative night CM / order", f"{q7.get('city', '')}: {fmt_inr_exact(q7.get('cm_per_night_order_inr', 0))} (Total: {fmt_inr_exact(q7.get('total_night_cm_inr', 0))})"),
        (8, "Night repeat rate (>=2 night orders)", f"{q8.get('repeat_rate_pct', 0):.2f}% ({q8.get('repeat_customers', 0):,} / {q8.get('night_customers', 0):,})"),
        (9, "Refund rate (Refunded GMV / GMV %)", f"Night: {q9.get('Night', 0):.2f}% | Day: {q9.get('Day', 0):.2f}%"),
        (10, "Duplicate order rows removed", f"{bq.get('q10_duplicates_removed', 0):,}"),
        (11, "Raw rows with UTC timestamps", f"{bq.get('q11_utc_raw_rows', 0):,}"),
        (12, "Experiment night orders/user & % lift", f"free_delivery: {ft.get('night_orders_per_user', 0):.4f} | control: {ct.get('night_orders_per_user', 0):.4f} | Lift: {ft.get('frequency_lift_pct', 0):+.2f}%"),
    ]
    return pd.DataFrame(rows, columns=["Q.No", "Business Question", "Final Answer"])


def build_executive_summary_pdf(summary: dict, filter_badge: str = "") -> Optional[bytes]:
    """Generate a clean Executive Summary PDF via reportlab (returns None if unavailable)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        return None

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=38, bottomMargin=38)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("ZTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#111827"), spaceAfter=4)
    sub_style = ParagraphStyle("ZSub", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#64748B"), spaceAfter=12)
    h2_style = ParagraphStyle("ZH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#2563EB"), spaceBefore=10, spaceAfter=6)
    body_style = ParagraphStyle("ZBody", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B"))

    elements = [
        Paragraph("Zippto Night Owl Analytics — Executive Summary", title_style),
        Paragraph(f"India AI Open Round 2  |  Scope: {filter_badge or 'Full post-launch dataset (Weeks 9–16)'}", sub_style),
        Paragraph(
            "<b>Strategic Verdict — MODIFY &amp; FOCUS:</b> Night delivery loses INR 24.36/order overall (-INR 7.15 L over 8 weeks), "
            "but under the paid INR 25 fee (control), Bengaluru (+INR 7.57/order) and Mumbai (+INR 1.33/order) are already profitable. "
            "Sunset blanket free delivery (whose lift decayed from +36.57% in Wk 9 to -0.03% in Wk 16) and consolidate low-density "
            "night hubs in Hyderabad and Gurugram.",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph("Mandatory 12 Business Questions (Verified DuckDB SQL)", h2_style),
    ]

    bq_df = build_business_questions_df(summary)
    tbl_data = [["Q#", "Business Question", "Verified Answer"]]
    for _, r in bq_df.iterrows():
        ans_clean = str(r["Final Answer"]).replace("₹", "INR ").replace("−", "-")
        tbl_data.append([str(r["Q.No"]), Paragraph(str(r["Business Question"]), body_style), Paragraph(ans_clean, body_style)])

    t = Table(tbl_data, colWidths=[28, 215, 272])
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 1), (0, -1), 8.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(t)
    doc.build(elements)
    return buf.getvalue()


def render_report_exports(
    filtered_df: pd.DataFrame,
    exp_metrics_df: pd.DataFrame,
    summary: dict,
    filter_badge: str = "",
) -> None:
    """Render working CSV & Executive Summary PDF download buttons."""
    st.markdown("### Downloadable Business Reports")
    st.caption("All CSV exports reflect your currently active sidebar filters; Q1–Q12 & PDF reflect the official validated dataset.")

    # City performance export (filtered)
    city_export = (
        filtered_df.groupby("city", as_index=False)
        .agg(
            delivered_orders=("orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            on_time_orders=("on_time_orders", "sum"),
        )
        if not filtered_df.empty
        else pd.DataFrame()
    )
    if not city_export.empty:
        city_export["cm_per_order"] = (city_export["contribution_margin"] / city_export["delivered_orders"]).round(2)
        city_export["on_time_pct"] = (100.0 * city_export["on_time_orders"] / city_export["delivered_orders"]).round(2)
        city_export["refund_rate_pct"] = (100.0 * city_export["refunded_gmv"] / city_export["gross_gmv"]).round(2)

    # Hourly profitability export (filtered)
    hourly_export = (
        filtered_df.groupby(["hour_ist", "period"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
        )
        .sort_values("hour_ist")
        if not filtered_df.empty
        else pd.DataFrame()
    )
    if not hourly_export.empty:
        hourly_export["cm_per_order"] = (hourly_export["contribution_margin"] / hourly_export["orders"]).round(2)

    bq_export = build_business_questions_df(summary)

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.download_button(
            "⬇ City Perf. CSV",
            data=city_export.to_csv(index=False).encode("utf-8"),
            file_name="zippto_city_performance.csv",
            mime="text/csv",
            width="stretch",
            disabled=city_export.empty,
        )
    with c2:
        st.download_button(
            "⬇ Hourly Prof. CSV",
            data=hourly_export.to_csv(index=False).encode("utf-8"),
            file_name="zippto_hourly_profitability.csv",
            mime="text/csv",
            width="stretch",
            disabled=hourly_export.empty,
        )
    with c3:
        st.download_button(
            "⬇ Experiment CSV",
            data=exp_metrics_df.to_csv(index=False).encode("utf-8"),
            file_name="zippto_experiment_results.csv",
            mime="text/csv",
            width="stretch",
        )
    with c4:
        st.download_button(
            "⬇ Q1–Q12 Table CSV",
            data=bq_export.to_csv(index=False).encode("utf-8"),
            file_name="zippto_business_questions_q1_q12.csv",
            mime="text/csv",
            width="stretch",
        )
    with c5:
        pdf_bytes = build_executive_summary_pdf(summary, filter_badge)
        if pdf_bytes:
            st.download_button(
                "⬇ Exec Summary PDF",
                data=pdf_bytes,
                file_name="zippto_night_owl_executive_summary.pdf",
                mime="application/pdf",
                width="stretch",
            )
        else:
            st.button("PDF unavailable", disabled=True, width="stretch", help="Install reportlab to enable PDF export.")
