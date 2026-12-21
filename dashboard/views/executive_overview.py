"""Page 1: Executive Overview — 'Night Owl Intelligence'."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import (
    callout,
    fmt_inr,
    fmt_inr_exact,
    format_period_badge,
    kpi_card,
    page_header,
)
from dashboard.features.insight_engine import generate_executive_insights, render_insight_cards
from dashboard.theme import PALETTE, style_plotly


def render(filtered_df: pd.DataFrame, summary: dict, filter_state: dict) -> None:
    page_header(
        "Night Owl Intelligence",
        "Understanding delivery economics, customer behaviour and growth opportunities.",
        badge_text=format_period_badge(filter_state),
    )

    if filtered_df.empty:
        st.warning("No orders match your current sidebar filters. Click **Reset Filters** to restore defaults.")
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
    night_cm = float(night_df["contribution_margin"].sum()) / night_orders if night_orders else None
    day_cm = float(day_df["contribution_margin"].sum()) / day_orders if day_orders else None
    repeat_rate = float(summary.get("business_questions", {}).get("q8_night_repeat_rate", {}).get("repeat_rate_pct", 0.0))

    # Row 1: 5 core KPI cards
    r1 = st.columns(5)
    with r1[0]:
        kpi_card("Delivered Orders", f"{total_orders:,}", f"Wks {filter_state['week_range'][0]}–{filter_state['week_range'][1]}", "info", "📦")
    with r1[1]:
        kpi_card("Net GMV", fmt_inr(net_gmv), f"Refund rate: {refund_pct:.2f}%", "info", "💰")
    with r1[2]:
        kpi_card("Avg Order Value", f"₹{aov:,.2f}", "Gross GMV / Orders", "sec", "🛒")
    with r1[3]:
        kpi_card("Night Order Share", f"{night_share:.2f}%", f"{night_orders:,} night orders", "sec", "🌙")
    with r1[4]:
        kpi_card("On-Time Delivery", f"{on_time_pct:.2f}%", "Delivered ≤ promised", "pos" if on_time_pct >= 70 else "warn", "⏱️")

    # Row 2: 4 margin & retention KPI cards
    r2 = st.columns(4)
    with r2[0]:
        kpi_card("Overall CM / Order", fmt_inr_exact(overall_cm), fmt_inr(float(filtered_df["contribution_margin"].sum())) + " total", "pos" if overall_cm >= 0 else "neg", "📊")
    with r2[1]:
        if night_cm is not None:
            kpi_card("Night CM / Order", fmt_inr_exact(night_cm), fmt_inr(float(night_df["contribution_margin"].sum())) + " total", "pos" if night_cm >= 0 else "neg", "🦉")
        else:
            kpi_card("Night CM / Order", "N/A", "Enable Night in filter", "neutral", "🦉")
    with r2[2]:
        if day_cm is not None:
            kpi_card("Day CM / Order", fmt_inr_exact(day_cm), fmt_inr(float(day_df["contribution_margin"].sum())) + " total", "pos" if day_cm >= 0 else "neg", "☀️")
        else:
            kpi_card("Day CM / Order", "N/A", "Enable Day in filter", "neutral", "☀️")
    with r2[3]:
        kpi_card("Night Repeat Rate", f"{repeat_rate:.2f}%", "≥2 night orders (full cohort)", "info", "🔁")

    # Dynamic Strategic Insight Panel
    if night_cm is not None:
        if night_cm < 0:
            callout(
                f"<strong>Strategic Assessment — Modify &amp; Focus:</strong> Night delivery operates below break-even at "
                f"<strong>{fmt_inr_exact(night_cm)}/order</strong> (total <strong>{fmt_inr(float(night_df['contribution_margin'].sum()))}</strong>). "
                "Paid-fee cohorts reveal positive margins in high-density cities (Bengaluru, Mumbai), while low-density hubs and waived fees drive losses. "
                "Use the <em>Night Operations Simulator</em> under <strong>Bonus Intelligence</strong> to test pricing and store-count levers.",
                tone="neg",
            )
        else:
            callout(
                f"<strong>Strategic Assessment — Profitable Slice:</strong> Under the current filters, Night delivery is contribution-positive at "
                f"<strong>{fmt_inr_exact(night_cm)}/order</strong> (total <strong>{fmt_inr(float(night_df['contribution_margin'].sum()))}</strong>).",
                tone="pos",
            )

    # Trend Row: Daily Orders & Daily GMV
    daily = (
        filtered_df.groupby(["order_date_ist", "period"], as_index=False)
        .agg(orders=("orders", "sum"), net_gmv=("net_gmv", "sum"))
        .sort_values("order_date_ist")
    )
    cmap = {"Night": PALETTE["secondary"], "Day": PALETTE["primary"]}

    c1, c2 = st.columns(2)
    with c1:
        fig_ord = px.line(daily, x="order_date_ist", y="orders", color="period", color_discrete_map=cmap)
        fig_ord.update_traces(line=dict(width=2.4))
        st.plotly_chart(style_plotly(fig_ord, "Daily Delivered Orders Trend", "Orders", "Date (IST)", height=310), width="stretch")
    with c2:
        fig_gmv = px.area(daily, x="order_date_ist", y="net_gmv", color="period", color_discrete_map=cmap)
        st.plotly_chart(style_plotly(fig_gmv, "Daily Net GMV Trend (₹)", "Net GMV (₹)", "Date (IST)", height=310), width="stretch")

    # Margin & Cost Breakdown Row
    p_agg = filtered_df.groupby("period", as_index=False).agg(
        orders=("orders", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        contribution_margin=("contribution_margin", "sum"),
    )
    p_agg["avg_net_rev"] = p_agg["net_revenue"] / p_agg["orders"]
    p_agg["avg_rider"] = p_agg["rider_cost"] / p_agg["orders"]
    p_agg["avg_pkg"] = p_agg["packaging_cost"] / p_agg["orders"]
    p_agg["avg_store"] = p_agg["night_store_cost"] / p_agg["orders"]
    p_agg["cm_per_order"] = p_agg["contribution_margin"] / p_agg["orders"]

    c3, c4 = st.columns(2)
    with c3:
        colors_cm = [PALETTE["positive"] if v >= 0 else PALETTE["negative"] for v in p_agg["cm_per_order"]]
        fig_cm = go.Figure(
            go.Bar(
                x=p_agg["period"], y=p_agg["cm_per_order"], marker_color=colors_cm,
                text=p_agg["cm_per_order"].map(lambda v: fmt_inr_exact(v)),
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>CM/Order: ₹%{y:,.2f}<extra></extra>",
            )
        )
        fig_cm.add_hline(y=0, line_dash="dash", line_color=PALETTE["navy"], line_width=1)
        st.plotly_chart(style_plotly(fig_cm, "Night vs Day Contribution Margin per Order (₹)", "CM / Order (₹)", height=310), width="stretch")
    with c4:
        fig_brk = go.Figure()
        fig_brk.add_trace(go.Bar(name="Net Revenue", x=p_agg["period"], y=p_agg["avg_net_rev"], marker_color=PALETTE["positive"]))
        fig_brk.add_trace(go.Bar(name="Rider Cost", x=p_agg["period"], y=-p_agg["avg_rider"], marker_color=PALETTE["warning"]))
        fig_brk.add_trace(go.Bar(name="Packaging", x=p_agg["period"], y=-p_agg["avg_pkg"], marker_color="#60A5FA"))
        fig_brk.add_trace(go.Bar(name="Night Store Cost", x=p_agg["period"], y=-p_agg["avg_store"], marker_color=PALETTE["negative"]))
        fig_brk.update_layout(barmode="relative")
        fig_brk.add_hline(y=0, line_color=PALETTE["navy"], line_width=1)
        st.plotly_chart(style_plotly(fig_brk, "Per-Order Revenue vs Cost Breakdown (₹)", "₹ / Order", height=310), width="stretch")

    # Weekly order trend
    weekly = filtered_df.groupby(["week_num", "period"], as_index=False)["orders"].sum().sort_values("week_num")
    fig_wk = px.bar(weekly, x="week_num", y="orders", color="period", barmode="stack", color_discrete_map=cmap)
    st.plotly_chart(style_plotly(fig_wk, "Weekly Delivered Orders Trend", "Orders", "Week Number", height=280), width="stretch")

    # Automated Executive Insight Engine (5 distinct categories)
    st.markdown("#### Executive Insight Engine")
    render_insight_cards(generate_executive_insights(filtered_df, summary))

    with st.expander("Refund Sensitivity Check (Unit Economics Assumptions)"):
        sens = filtered_df.groupby("period", as_index=False).agg(
            orders=("orders", "sum"),
            cm_primary=("contribution_margin", "sum"),
            cm_pre=("contribution_margin_pre_refund", "sum"),
            cm_full=("contribution_margin_full_writeoff", "sum"),
        )
        sens["Primary: 22% on (GMV − Ref − Disc) + Fee"] = (sens["cm_primary"] / sens["orders"]).round(2)
        sens["Sens A: Pre-refund formula (literal cost_sheet)"] = (sens["cm_pre"] / sens["orders"]).round(2)
        sens["Sens B: 100% refund write-off"] = (sens["cm_full"] / sens["orders"]).round(2)
        st.dataframe(
            sens[["period", "orders", "Primary: 22% on (GMV − Ref − Disc) + Fee", "Sens A: Pre-refund formula (literal cost_sheet)", "Sens B: 100% refund write-off"]],
            width="stretch",
            hide_index=True,
        )
