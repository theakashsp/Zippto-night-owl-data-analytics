"""Page 3: City Performance."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components import fmt_inr, kpi_card
from src.config import COLORS
from src.visualizations import apply_theme, city_cm_chart


def render(filtered_df: pd.DataFrame, filter_state: dict) -> None:
    st.title("City Performance")
    st.markdown(
        '<p class="section-caption">Net GMV ranking, night vs day profitability, refund rates, and daily city trends</p>',
        unsafe_allow_html=True,
    )

    if filtered_df.empty:
        st.warning("No data matches the current filters.")
        return

    city_all = (
        filtered_df.groupby("city", as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            contribution_margin=("contribution_margin", "sum"),
        )
        .sort_values("net_gmv", ascending=False)
    )
    city_all["refund_rate_pct"] = 100.0 * city_all["refunded_gmv"] / city_all["gross_gmv"]
    city_all["on_time_pct"] = 100.0 * city_all["on_time_orders"] / city_all["orders"]
    city_all["cm_per_order"] = city_all["contribution_margin"] / city_all["orders"]

    city_period = (
        filtered_df.groupby(["city", "period"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            refunded_gmv=("refunded_gmv", "sum"),
        )
    )
    city_period["cm_per_order"] = city_period["contribution_margin"] / city_period["orders"]

    night_city = city_period[city_period["period"] == "Night"].copy()
    day_city = city_period[city_period["period"] == "Day"].copy()

    # Top city KPIs
    top_city = city_all.iloc[0]
    c1, c2, c3 = st.columns(3)
    with c1:
        kpi_card("Top City by Net GMV", str(top_city["city"]), fmt_inr(float(top_city["net_gmv"])))
    with c2:
        if not night_city.empty:
            worst = night_city.sort_values("cm_per_order").iloc[0]
            kpi_card("Most Negative Night CM/Ord", str(worst["city"]), f"₹{worst['cm_per_order']:,.2f} / order", "neg")
        else:
            kpi_card("Most Negative Night CM/Ord", "N/A", "Select Night in filter")
    with c3:
        if not night_city.empty:
            best_n = night_city.sort_values("cm_per_order", ascending=False).iloc[0]
            kpi_card("Best Night CM/Ord", str(best_n["city"]), f"₹{best_n['cm_per_order']:,.2f} / order", "pos" if best_n["cm_per_order"] >= 0 else "neg")
        else:
            kpi_card("Best Night CM/Ord", "N/A", "Select Night in filter")

    # Summary table combining overall, Night, and Day
    tbl = city_all[["city", "orders", "net_gmv", "refund_rate_pct", "on_time_pct"]].merge(
        night_city[["city", "orders", "cm_per_order"]].rename(columns={"orders": "night_orders", "cm_per_order": "night_cm_per_order"}),
        on="city",
        how="left",
    ).merge(
        day_city[["city", "cm_per_order"]].rename(columns={"cm_per_order": "day_cm_per_order"}),
        on="city",
        how="left",
    )
    tbl.columns = ["City", "Total Orders", "Net GMV (₹)", "Refund Rate (%)", "On-Time (%)", "Night Orders", "Night CM/Ord (₹)", "Day CM/Ord (₹)"]
    st.dataframe(tbl.round(2), width="stretch", hide_index=True)

    col1, col2 = st.columns(2)
    with col1:
        fig_gmv = px.bar(
            city_all.sort_values("net_gmv"),
            y="city",
            x="net_gmv",
            orientation="h",
            text=city_all.sort_values("net_gmv")["net_gmv"].map(fmt_inr),
            color_discrete_sequence=[COLORS["blue"]],
        )
        fig_gmv.update_traces(textposition="outside")
        st.plotly_chart(apply_theme(fig_gmv, "Net GMV Ranking by City (₹)", "", "Net GMV (₹)"), width="stretch")
    with col2:
        if not night_city.empty:
            st.plotly_chart(
                city_cm_chart(night_city.rename(columns={"cm_per_order": "cm_per_night_order"}), title="Night CM per Order by City (₹)"),
                width="stretch",
            )
        else:
            st.info("Enable 'Night' in the Period filter to view Night CM per order by city.")

    col3, col4 = st.columns(2)
    with col3:
        fig_nd = px.bar(
            city_period,
            x="city",
            y="cm_per_order",
            color="period",
            barmode="group",
            color_discrete_map={"Night": COLORS["red"], "Day": COLORS["blue"]},
            text=city_period["cm_per_order"].map(lambda v: f"₹{v:,.1f}"),
        )
        fig_nd.update_traces(textposition="outside")
        fig_nd.add_hline(y=0, line_dash="dash", line_color=COLORS["navy"], line_width=1)
        st.plotly_chart(apply_theme(fig_nd, "Night vs Day CM per Order by City (₹)", "CM / Order (₹)", ""), width="stretch")
    with col4:
        trend = (
            filtered_df.groupby(["week_num", "city"], as_index=False)["orders"]
            .sum()
            .sort_values("week_num")
        )
        fig_tr = px.line(trend, x="week_num", y="orders", color="city", markers=True)
        st.plotly_chart(apply_theme(fig_tr, "Weekly Order Trend by City", "Orders", "Week Number"), width="stretch")
