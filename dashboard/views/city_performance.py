"""Page 3: City Performance — Cards, Dual Ranking Distinction & Profitability Heatmap."""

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
from dashboard.features.profitability_heatmap import (
    build_city_metric_heatmap,
    build_night_profitability_heatmap,
)
from dashboard.theme import PALETTE, style_plotly


def render(filtered_df: pd.DataFrame, filter_state: dict) -> None:
    page_header(
        "City Performance",
        "Comparing Bengaluru, Mumbai, Gurugram & Hyderabad across GMV, unit economics, SLA, and night-hour profitability.",
        badge_text=format_period_badge(filter_state),
    )

    if filtered_df.empty:
        st.warning("No orders match the current sidebar filters.")
        return

    city_all = filtered_df.groupby("city", as_index=False).agg(
        orders=("orders", "sum"),
        on_time_orders=("on_time_orders", "sum"),
        gross_gmv=("gross_gmv", "sum"),
        refunded_gmv=("refunded_gmv", "sum"),
        net_gmv=("net_gmv", "sum"),
        cm=("contribution_margin", "sum"),
    )
    city_all["refund_pct"] = 100.0 * city_all["refunded_gmv"] / city_all["gross_gmv"]
    city_all["on_time_pct"] = 100.0 * city_all["on_time_orders"] / city_all["orders"]
    city_all = city_all.sort_values("net_gmv", ascending=False)

    city_period = filtered_df.groupby(["city", "period"], as_index=False).agg(
        orders=("orders", "sum"),
        cm=("contribution_margin", "sum"),
    )
    city_period["cm_per_order"] = city_period["cm"] / city_period["orders"]
    night_c = city_period[city_period["period"] == "Night"].copy()
    day_c = city_period[city_period["period"] == "Day"].copy()

    # Distinction KPI Callouts (Worst per order vs Largest total loss vs Best city)
    if not night_c.empty:
        worst_per_ord = night_c.sort_values("cm_per_order").iloc[0]
        worst_total = night_c.sort_values("cm").iloc[0]
        best_night = night_c.sort_values("cm_per_order", ascending=False).iloc[0]
        k1, k2, k3 = st.columns(3)
        with k1:
            kpi_card("Worst CM / Night Order", str(worst_per_ord["city"]), f"{fmt_inr_exact(worst_per_ord['cm_per_order'])}/ord ({int(worst_per_ord['orders']):,} ord)", "neg", "📉")
        with k2:
            kpi_card("Largest Total Night Loss", str(worst_total["city"]), f"{fmt_inr(worst_total['cm'])} total ({fmt_inr_exact(worst_total['cm_per_order'])}/ord)", "neg", "💸")
        with k3:
            kpi_card("Best Night Performer", str(best_night["city"]), f"{fmt_inr_exact(best_night['cm_per_order'])}/ord ({int(best_night['orders']):,} ord)", "pos" if best_night["cm_per_order"] >= 0 else "warn", "🏆")

        if worst_per_ord["city"] != worst_total["city"]:
            callout(
                f"<strong>Ranking Distinction:</strong> <strong>{worst_per_ord['city']}</strong> has the most negative night margin "
                f"<strong>per order</strong> ({fmt_inr_exact(worst_per_ord['cm_per_order'])}), whereas <strong>{worst_total['city']}</strong> "
                f"drives the largest <strong>total</strong> night contribution loss ({fmt_inr(worst_total['cm'])}) because it handles more night orders "
                f"({int(worst_total['orders']):,} vs {int(worst_per_ord['orders']):,}).",
                tone="warn",
            )

    # 4 Modern City Performance Cards
    cards_df = (
        city_all.merge(night_c[["city", "orders", "cm_per_order"]].rename(columns={"orders": "night_orders", "cm_per_order": "night_cm"}), on="city", how="left")
        .merge(day_c[["city", "cm_per_order"]].rename(columns={"cm_per_order": "day_cm"}), on="city", how="left")
    )
    cols = st.columns(min(len(cards_df), 4))
    for i, (_, r) in enumerate(cards_df.iterrows()):
        n_cm_val = r["night_cm"]
        d_cm_val = r["day_cm"]
        n_badge = ('pos', fmt_inr_exact(n_cm_val)) if (pd.notna(n_cm_val) and n_cm_val >= 0) else (('neg', fmt_inr_exact(n_cm_val)) if pd.notna(n_cm_val) else ('neutral', 'N/A'))
        with cols[i % len(cols)]:
            st.markdown(
                f"""
                <div class="z-card">
                    <div class="z-card-hdr">
                        <span class="z-card-title">{r['city']}</span>
                        <span class="z-badge {n_badge[0]}">Night {n_badge[1]}</span>
                    </div>
                    <div class="z-metric-row"><span>Net GMV</span><strong>{fmt_inr(r['net_gmv'])}</strong></div>
                    <div class="z-metric-row"><span>Delivered Orders</span><strong>{int(r['orders']):,}</strong></div>
                    <div class="z-metric-row"><span>Night Orders</span><strong>{int(r['night_orders']) if pd.notna(r['night_orders']) else 0:,}</strong></div>
                    <div class="z-metric-row"><span>Day CM / Order</span><strong style="color:{PALETTE['positive']}">{fmt_inr_exact(d_cm_val) if pd.notna(d_cm_val) else 'N/A'}</strong></div>
                    <div class="z-metric-row"><span>Refund Rate</span><strong>{r['refund_pct']:.2f}%</strong></div>
                    <div class="z-metric-row"><span>On-Time Delivery</span><strong>{r['on_time_pct']:.2f}%</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Novel Feature 2: City x Night Hour (00:00–03:00) Profitability Heatmap
    night_hm = build_night_profitability_heatmap(filtered_df)
    if night_hm is not None:
        st.plotly_chart(night_hm, width="stretch")

    # Ranking charts
    c1, c2 = st.columns(2)
    with c1:
        gmv_s = city_all.sort_values("net_gmv")
        fig_gmv = go.Figure(
            go.Bar(
                y=gmv_s["city"], x=gmv_s["net_gmv"], orientation="h",
                marker_color=PALETTE["primary"],
                text=gmv_s["net_gmv"].map(fmt_inr), textposition="outside",
            )
        )
        fig_gmv.update_layout(hovermode="y")
        st.plotly_chart(style_plotly(fig_gmv, "Net GMV Ranking by City (₹)", "", "Net GMV (₹)", height=290), width="stretch")
    with c2:
        if not night_c.empty:
            ns = night_c.sort_values("cm_per_order")
            fig_ncm = go.Figure(
                go.Bar(
                    y=ns["city"], x=ns["cm_per_order"], orientation="h",
                    marker_color=[PALETTE["positive"] if v >= 0 else PALETTE["negative"] for v in ns["cm_per_order"]],
                    text=ns["cm_per_order"].map(fmt_inr_exact), textposition="outside",
                )
            )
            fig_ncm.add_vline(x=0, line_dash="dash", line_color=PALETTE["navy"], line_width=1)
            fig_ncm.update_layout(hovermode="y")
            st.plotly_chart(style_plotly(fig_ncm, "Night Profitability Ranking (CM / Order, ₹)", "", "₹ / Order", height=290), width="stretch")
        else:
            st.info("Enable 'Night' in the Period filter to view Night profitability ranking.")

    # City Performance Matrix Heatmap
    matrix_hm = build_city_metric_heatmap(filtered_df)
    if matrix_hm is not None:
        st.plotly_chart(matrix_hm, width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        cmap = {"Night": PALETTE["secondary"], "Day": PALETTE["primary"]}
        fig_nd = px.bar(
            city_period, x="city", y="cm_per_order", color="period", barmode="group",
            color_discrete_map=cmap, text=city_period["cm_per_order"].map(lambda v: f"₹{v:,.1f}"),
        )
        fig_nd.update_traces(textposition="outside")
        fig_nd.add_hline(y=0, line_dash="dash", line_color=PALETTE["navy"], line_width=1)
        st.plotly_chart(style_plotly(fig_nd, "Night vs Day CM per Order by City (₹)", "CM / Order (₹)", height=300), width="stretch")
    with c4:
        trend = filtered_df.groupby(["week_num", "city"], as_index=False)["orders"].sum().sort_values("week_num")
        fig_tr = px.line(trend, x="week_num", y="orders", color="city", markers=True)
        st.plotly_chart(style_plotly(fig_tr, "Weekly Order Trends by City", "Orders", "Week Number", height=300), width="stretch")
