"""Page 2: Night vs Day Analysis — Hourly Workspace & Band Selector."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import (
    HOUR_BANDS,
    fmt_inr,
    fmt_inr_exact,
    format_period_badge,
    hours_from_bands,
    kpi_card,
    page_header,
)
from dashboard.features.profitability_heatmap import build_hourly_order_heatmap
from dashboard.theme import PALETTE, style_plotly


def render(filtered_df: pd.DataFrame, store_nights_df: pd.DataFrame, filter_state: dict) -> None:
    page_header(
        "Night vs Day Analysis",
        "Hourly demand patterns, delivery SLA reliability, refund dynamics, and store-night fixed cost leverage.",
        badge_text=format_period_badge(filter_state),
    )

    if filtered_df.empty:
        st.warning("No orders match the current sidebar filters.")
        return

    # Local interactive Hour-Band focus selector (refines filtered_df further without mutating global state)
    st.markdown("#### Quick Hour-Band Focus")
    band_options = ["All Filtered Hours"] + list(HOUR_BANDS.keys())
    selected_focus = st.radio(
        "Hour band",
        options=band_options,
        horizontal=True,
        label_visibility="collapsed",
        key="nd_band_focus",
    )
    work_df = (
        filtered_df[filtered_df["hour_ist"].isin(hours_from_bands([selected_focus]))].copy()
        if selected_focus != "All Filtered Hours"
        else filtered_df.copy()
    )
    if work_df.empty:
        st.info(f"No orders exist in **{selected_focus}** (note: Zippto operates 00:00–04:00 & 06:00–24:00 IST).")
        return

    # Night vs Day comparison cards
    p_df = work_df.groupby("period", as_index=False).agg(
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
    p_df["aov"] = p_df["gross_gmv"] / p_df["orders"]
    p_df["on_time_pct"] = 100.0 * p_df["on_time_orders"] / p_df["orders"]
    p_df["refund_pct"] = 100.0 * p_df["refunded_gmv"] / p_df["gross_gmv"]
    p_df["avg_rev"] = p_df["net_revenue"] / p_df["orders"]
    p_df["avg_rider"] = p_df["rider_cost"] / p_df["orders"]
    p_df["avg_pkg"] = p_df["packaging_cost"] / p_df["orders"]
    p_df["avg_store"] = p_df["night_store_cost"] / p_df["orders"]
    p_df["cm_per_order"] = p_df["contribution_margin"] / p_df["orders"]

    card_cols = st.columns(max(len(p_df), 1))
    for i, (_, r) in enumerate(p_df.iterrows()):
        is_night = r["period"] == "Night"
        icon = "🌙" if is_night else "☀️"
        tone = "pos" if r["cm_per_order"] >= 0 else "neg"
        with card_cols[i]:
            st.markdown(
                f"""
                <div class="z-card">
                    <div class="z-card-hdr">
                        <span class="z-card-title">{icon} {r['period']} Operations</span>
                        <span class="z-badge {tone}">{fmt_inr_exact(r['cm_per_order'])} / ord</span>
                    </div>
                    <div class="z-metric-row"><span>Delivered Orders</span><strong>{int(r['orders']):,}</strong></div>
                    <div class="z-metric-row"><span>Gross GMV / AOV</span><strong>{fmt_inr(r['gross_gmv'])} (₹{r['aov']:,.2f})</strong></div>
                    <div class="z-metric-row"><span>On-Time Delivery</span><strong>{r['on_time_pct']:.2f}%</strong></div>
                    <div class="z-metric-row"><span>Refund Rate (GMV)</span><strong>{r['refund_pct']:.2f}%</strong></div>
                    <div class="z-metric-row"><span>Rider / Pkg / Store per Ord</span><strong>₹{r['avg_rider']:.1f} / ₹{r['avg_pkg']:.1f} / ₹{r['avg_store']:.1f}</strong></div>
                    <div class="z-metric-row"><span>Total Contribution</span><strong style="color:{PALETTE['positive'] if r['contribution_margin'] >= 0 else PALETTE['negative']}">{fmt_inr(r['contribution_margin'])}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Day x Hour order heatmap
    hm = build_hourly_order_heatmap(work_df)
    if hm is not None:
        st.plotly_chart(hm, width="stretch")

    # Hourly charts
    hourly = (
        work_df.groupby(["hour_ist", "period"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
            contribution_margin=("contribution_margin", "sum"),
        )
        .sort_values("hour_ist")
    )
    hourly["hour_label"] = hourly["hour_ist"].astype(str).str.zfill(2) + ":00"
    hourly["cm_per_order"] = hourly["contribution_margin"] / hourly["orders"]
    hourly["on_time_pct"] = 100.0 * hourly["on_time_orders"] / hourly["orders"]
    hourly["refund_pct"] = 100.0 * hourly["refunded_gmv"] / hourly["gross_gmv"]

    fig_hcm = go.Figure(
        go.Bar(
            x=hourly["hour_label"],
            y=hourly["cm_per_order"],
            marker_color=[PALETTE["positive"] if v >= 0 else PALETTE["negative"] for v in hourly["cm_per_order"]],
            text=hourly["cm_per_order"].map(lambda v: f"₹{v:,.1f}"),
            textposition="outside",
            hovertemplate="<b>%{x} IST</b><br>CM/Order: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig_hcm.add_hline(y=0, line_dash="dash", line_color=PALETTE["navy"], line_width=1)
    st.plotly_chart(style_plotly(fig_hcm, "Hourly Contribution Margin per Order (IST)", "CM / Order (₹)", "Hour (IST)", height=320), width="stretch")

    c1, c2 = st.columns(2)
    cmap = {"Night": PALETTE["secondary"], "Day": PALETTE["primary"]}
    with c1:
        fig_gmv = px.bar(hourly, x="hour_label", y="gross_gmv", color="period", color_discrete_map=cmap)
        st.plotly_chart(style_plotly(fig_gmv, "Hourly Gross GMV (₹)", "GMV (₹)", "Hour (IST)", height=290), width="stretch")
    with c2:
        fig_sla = go.Figure(
            go.Scatter(x=hourly["hour_label"], y=hourly["on_time_pct"], mode="lines+markers", line=dict(color=PALETTE["positive"], width=2.5), name="On-Time %")
        )
        st.plotly_chart(style_plotly(fig_sla, "On-Time Delivery Trend by Hour (%)", "On-Time (%)", "Hour (IST)", height=290), width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        fig_ref = px.bar(p_df, x="period", y="refund_pct", color="period", color_discrete_map=cmap, text=p_df["refund_pct"].map(lambda v: f"{v:.2f}%"))
        fig_ref.update_traces(textposition="outside", showlegend=False)
        st.plotly_chart(style_plotly(fig_ref, "Refund Rate Comparison (% of GMV)", "Refund Rate (%)", height=280), width="stretch")
    with c4:
        fig_cost = go.Figure()
        fig_cost.add_trace(go.Bar(name="Rider Cost", x=p_df["period"], y=p_df["avg_rider"], marker_color=PALETTE["warning"]))
        fig_cost.add_trace(go.Bar(name="Packaging", x=p_df["period"], y=p_df["avg_pkg"], marker_color="#60A5FA"))
        fig_cost.add_trace(go.Bar(name="Night Store Cost", x=p_df["period"], y=p_df["avg_store"], marker_color=PALETTE["negative"]))
        fig_cost.update_layout(barmode="stack")
        st.plotly_chart(style_plotly(fig_cost, "Average Cost Breakdown per Order (₹)", "Cost / Order (₹)", height=280), width="stretch")

    # Store-night utilization section
    st.markdown("#### Store-Night Utilization (₹2,300 Fixed Cost / Store-Night)")
    sn = store_nights_df[store_nights_df["city"].isin(filter_state["cities"])].copy()
    if not sn.empty:
        k1, k2, k3 = st.columns(3)
        with k1:
            kpi_card("Total Store-Nights", f"{len(sn):,}", f"{sn['store_id'].nunique()} night-enabled stores", "info", "🏪")
        with k2:
            kpi_card("Zero-Order Store-Nights", f"{int(sn['is_zero_order_store_night'].sum()):,}", "All fixed costs included", "pos", "⭕")
        with k3:
            kpi_card("Avg Orders / Store-Night", f"{sn['store_night_orders'].mean():.1f}", fmt_inr(float(sn["night_store_fixed_cost"].sum())) + " fixed cost", "sec", "📦")
        fig_sn = px.histogram(sn, x="store_night_orders", color="city", nbins=24, barmode="overlay", opacity=0.72)
        st.plotly_chart(style_plotly(fig_sn, "Distribution of Night Orders per Store-Night", "Store-Nights", "Orders / Store-Night", height=270), width="stretch")
