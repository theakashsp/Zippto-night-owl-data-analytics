"""Page 2: Night vs Day Deep Dive & Hourly Unit Economics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import fmt_inr, kpi_card
from src.config import COLORS
from src.visualizations import apply_theme, hourly_cm_chart, revenue_vs_cost_breakdown


def render(filtered_df: pd.DataFrame, store_nights_df: pd.DataFrame, filter_state: dict) -> None:
    st.title("Night vs Day & Hourly Analysis")
    st.markdown(
        '<p class="section-caption">Order volume, basket size, SLA reliability, refund rates, and unit economics by hour (IST)</p>',
        unsafe_allow_html=True,
    )

    if filtered_df.empty:
        st.warning("No data matches the current filters.")
        return

    period_df = (
        filtered_df.groupby("period", as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
        )
    )
    period_df["aov"] = period_df["gross_gmv"] / period_df["orders"]
    period_df["on_time_pct"] = 100.0 * period_df["on_time_orders"] / period_df["orders"]
    period_df["refund_rate_pct"] = 100.0 * period_df["refunded_gmv"] / period_df["gross_gmv"]
    period_df["avg_net_revenue"] = period_df["net_revenue"] / period_df["orders"]
    period_df["avg_rider_cost"] = period_df["rider_cost"] / period_df["orders"]
    period_df["avg_packaging_cost"] = period_df["packaging_cost"] / period_df["orders"]
    period_df["avg_night_store_cost"] = period_df["night_store_cost"] / period_df["orders"]
    period_df["cm_per_order"] = period_df["contribution_margin"] / period_df["orders"]

    # Summary comparison table
    display_tbl = period_df[
        ["period", "orders", "aov", "on_time_pct", "refund_rate_pct", "avg_rider_cost", "avg_packaging_cost", "avg_night_store_cost", "cm_per_order"]
    ].copy()
    display_tbl.columns = ["Period", "Orders", "AOV (₹)", "On-Time (%)", "Refund Rate (%)", "Rider Cost/Ord (₹)", "Pkg Cost/Ord (₹)", "Store Cost/Ord (₹)", "CM/Ord (₹)"]
    st.dataframe(display_tbl.round(2), width="stretch", hide_index=True)

    # Hourly aggregation
    hourly = (
        filtered_df.groupby(["hour_ist", "period"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
            rider_cost=("rider_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            sum_delivered_minutes=("sum_delivered_minutes", "sum"),
        )
        .sort_values("hour_ist")
    )
    hourly["cm_per_order"] = hourly["contribution_margin"] / hourly["orders"]
    hourly["on_time_pct"] = 100.0 * hourly["on_time_orders"] / hourly["orders"]
    hourly["avg_deliv_min"] = hourly["sum_delivered_minutes"] / hourly["orders"]
    hourly["hour_label"] = hourly["hour_ist"].astype(str).str.zfill(2) + ":00"

    st.plotly_chart(hourly_cm_chart(hourly), width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        fig_vol = px.bar(
            hourly,
            x="hour_label",
            y="orders",
            color="period",
            color_discrete_map={"Night": COLORS["red"], "Day": COLORS["blue"]},
        )
        st.plotly_chart(apply_theme(fig_vol, "Hourly Order Volume (IST)", "Orders", "Hour (IST)"), width="stretch")
    with c2:
        fig_gmv = px.bar(
            hourly,
            x="hour_label",
            y="gross_gmv",
            color="period",
            color_discrete_map={"Night": COLORS["red"], "Day": COLORS["blue"]},
        )
        st.plotly_chart(apply_theme(fig_gmv, "Hourly Gross GMV (₹)", "GMV (₹)", "Hour (IST)"), width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        fig_sla = go.Figure()
        fig_sla.add_trace(
            go.Scatter(
                x=hourly["hour_label"],
                y=hourly["on_time_pct"],
                mode="lines+markers",
                name="On-Time %",
                line=dict(color=COLORS["green"], width=2.5),
            )
        )
        st.plotly_chart(apply_theme(fig_sla, "Hourly On-Time Delivery Rate (%)", "On-Time (%)", "Hour (IST)"), width="stretch")
    with c4:
        st.plotly_chart(revenue_vs_cost_breakdown(period_df), width="stretch")

    # Store-night utilization section
    st.subheader("Night Store-Night Utilization (Fixed Cost ₹2,300 / Store-Night)")
    sn_filtered = store_nights_df[store_nights_df["city"].isin(filter_state["cities"])].copy()
    if not sn_filtered.empty:
        k1, k2, k3 = st.columns(3)
        zero_sn = int(sn_filtered["is_zero_order_store_night"].sum())
        total_sn = len(sn_filtered)
        with k1:
            kpi_card("Total Store-Nights", f"{total_sn:,}", f"{sn_filtered['store_id'].nunique()} night-enabled stores")
        with k2:
            kpi_card("Zero-Order Store-Nights", f"{zero_sn:,}", "All ₹2,300 fixed costs included")
        with k3:
            kpi_card("Avg Orders / Store-Night", f"{sn_filtered['store_night_orders'].mean():.1f}", fmt_inr(float(sn_filtered['night_store_fixed_cost'].sum())) + " fixed cost")

        fig_hist = px.histogram(
            sn_filtered,
            x="store_night_orders",
            color="city",
            nbins=25,
            barmode="overlay",
            opacity=0.75,
        )
        st.plotly_chart(apply_theme(fig_hist, "Distribution of Night Orders per Store-Night", "Store-Nights", "Orders / Store-Night"), width="stretch")
