"""Page 1: Executive Overview."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import fmt_inr, kpi_card
from src.config import COLORS
from src.visualizations import apply_theme, bar_night_vs_day, revenue_vs_cost_breakdown


def render(filtered_df: pd.DataFrame, summary: dict, filter_state: dict) -> None:
    st.title("Executive Overview")
    st.markdown(
        '<p class="section-caption">Zippto Night Owl (00:00–04:00 IST) vs Day Delivery — Performance, Unit Economics & Strategic Verdict</p>',
        unsafe_allow_html=True,
    )

    if filtered_df.empty:
        st.warning("No orders match the current filter selection. Widen your sidebar filters.")
        return

    total_orders = int(filtered_df["orders"].sum())
    gross_gmv = float(filtered_df["gross_gmv"].sum())
    net_gmv = float(filtered_df["net_gmv"].sum())
    aov = gross_gmv / total_orders if total_orders else 0.0
    on_time_pct = 100.0 * float(filtered_df["on_time_orders"].sum()) / total_orders if total_orders else 0.0
    refund_pct = 100.0 * float(filtered_df["refunded_gmv"].sum()) / gross_gmv if gross_gmv else 0.0

    night_df = filtered_df[filtered_df["period"] == "Night"]
    day_df = filtered_df[filtered_df["period"] == "Day"]
    night_orders = int(night_df["orders"].sum())
    day_orders = int(day_df["orders"].sum())
    night_share = 100.0 * night_orders / total_orders if total_orders else 0.0

    overall_cm = float(filtered_df["contribution_margin"].sum()) / total_orders if total_orders else 0.0
    night_cm = float(night_df["contribution_margin"].sum()) / night_orders if night_orders else 0.0
    day_cm = float(day_df["contribution_margin"].sum()) / day_orders if day_orders else 0.0

    repeat_rate = summary.get("business_questions", {}).get("q8_night_repeat_rate", {}).get("repeat_rate_pct", 0.0)

    # KPI Row 1
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        kpi_card("Delivered Orders", f"{total_orders:,}", f"Weeks {filter_state['week_range'][0]}–{filter_state['week_range'][1]}")
    with c2:
        kpi_card("Net GMV", fmt_inr(net_gmv), f"Refund rate: {refund_pct:.2f}%")
    with c3:
        kpi_card("Avg Order Value", f"₹{aov:,.2f}", "Gross GMV / Orders")
    with c4:
        kpi_card("Night Order Share", f"{night_share:.2f}%", f"{night_orders:,} night orders")
    with c5:
        kpi_card("On-Time Delivery", f"{on_time_pct:.2f}%", "delivered ≤ promised")

    # KPI Row 2
    d1, d2, d3, d4 = st.columns(4)
    with d1:
        kpi_card("Overall CM / Order", f"₹{overall_cm:,.2f}", fmt_inr(float(filtered_df["contribution_margin"].sum())) + " total", "pos" if overall_cm >= 0 else "neg")
    with d2:
        kpi_card("Night CM / Order", f"₹{night_cm:,.2f}", fmt_inr(float(night_df["contribution_margin"].sum())) + " total" if night_orders else "No night orders", "pos" if night_cm >= 0 else "neg")
    with d3:
        kpi_card("Day CM / Order", f"₹{day_cm:,.2f}", fmt_inr(float(day_df["contribution_margin"].sum())) + " total" if day_orders else "No day orders", "pos" if day_cm >= 0 else "neg")
    with d4:
        kpi_card("Night Repeat Rate", f"{repeat_rate:.2f}%", "Customers with ≥2 night orders (full period)")

    # Strategic verdict banner
    st.markdown(
        f"""
        <div class="callout-box {'callout-red' if night_cm < 0 else 'callout-green'}">
            <strong>Strategic Assessment:</strong> Night delivery is currently
            <strong>{'losing money' if night_cm < 0 else 'profitable'}</strong>
            at <strong>₹{night_cm:,.2f} per order</strong> (vs <strong>₹{day_cm:,.2f}</strong> during the day).
            High hourly rider costs (₹58 vs ₹34), smaller night baskets, waived delivery fees in the free-delivery arm,
            and ₹2,300/store-night fixed costs drive the gap. Rather than shutting down blindly or scaling nationwide,
            <strong>modify and focus operations</strong> on higher-density cities and peak night hours (00:00–02:00 IST)
            with targeted minimum-order thresholds and sunsetted blanket free delivery.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Trend charts
    col_left, col_right = st.columns(2)
    daily = (
        filtered_df.groupby(["order_date_ist", "period"], as_index=False)
        .agg(orders=("orders", "sum"), net_gmv=("net_gmv", "sum"))
        .sort_values("order_date_ist")
    )
    with col_left:
        fig_ord = px.line(
            daily,
            x="order_date_ist",
            y="orders",
            color="period",
            color_discrete_map={"Night": COLORS["red"], "Day": COLORS["blue"]},
            markers=False,
        )
        st.plotly_chart(
            apply_theme(fig_ord, "Daily Delivered Orders Trend (IST)", yaxis_title="Orders", xaxis_title="Date"),
            width="stretch",
        )
    with col_right:
        fig_gmv = px.area(
            daily,
            x="order_date_ist",
            y="net_gmv",
            color="period",
            color_discrete_map={"Night": COLORS["red"], "Day": COLORS["blue"]},
        )
        st.plotly_chart(
            apply_theme(fig_gmv, "Daily Net GMV Trend (₹)", yaxis_title="Net GMV (₹)", xaxis_title="Date"),
            width="stretch",
        )

    # Comparison charts
    col_a, col_b = st.columns(2)
    period_agg = (
        filtered_df.groupby("period", as_index=False)
        .agg(
            orders=("orders", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
        )
    )
    period_agg["avg_net_revenue"] = period_agg["net_revenue"] / period_agg["orders"]
    period_agg["avg_rider_cost"] = period_agg["rider_cost"] / period_agg["orders"]
    period_agg["avg_packaging_cost"] = period_agg["packaging_cost"] / period_agg["orders"]
    period_agg["avg_night_store_cost"] = period_agg["night_store_cost"] / period_agg["orders"]
    period_agg["cm_per_order"] = period_agg["contribution_margin"] / period_agg["orders"]

    with col_a:
        st.plotly_chart(
            bar_night_vs_day(period_agg, "cm_per_order", "Contribution Margin per Order: Night vs Day", "CM / Order (₹)", ",.2f"),
            width="stretch",
        )
    with col_b:
        st.plotly_chart(revenue_vs_cost_breakdown(period_agg), width="stretch")

    # Expandable Data Quality summary
    with st.expander("Pipeline Data Quality & Refund Sensitivity Check"):
        pnl_sens = filtered_df.groupby("period", as_index=False).agg(
            orders=("orders", "sum"),
            cm_primary=("contribution_margin", "sum"),
            cm_pre_refund=("contribution_margin_pre_refund", "sum"),
            cm_full_writeoff=("contribution_margin_full_writeoff", "sum"),
        )
        for col, label in [
            ("cm_primary", "Primary: 22% on (GMV - Refunds - Disc) + Fee"),
            ("cm_pre_refund", "Sensitivity A: Pre-refund formula (cost_sheet literal)"),
            ("cm_full_writeoff", "Sensitivity B: 100% refund write-off"),
        ]:
            pnl_sens[label] = (pnl_sens[col] / pnl_sens["orders"]).round(2)
        st.dataframe(
            pnl_sens[["period", "orders", "Primary: 22% on (GMV - Refunds - Disc) + Fee", "Sensitivity A: Pre-refund formula (cost_sheet literal)", "Sensitivity B: 100% refund write-off"]],
            width="stretch",
            hide_index=True,
        )
