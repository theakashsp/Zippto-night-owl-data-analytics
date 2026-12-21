"""Page 4: A/B Experiment Analysis (Free Delivery vs Control)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import kpi_card
from src.config import COLORS
from src.visualizations import apply_theme, weekly_lift_chart


def render(
    exp_city: pd.DataFrame,
    exp_weekly_city: pd.DataFrame,
    exp_balance: pd.DataFrame,
    exp_metrics: pd.DataFrame,
    exp_weekly_novelty: pd.DataFrame,
    summary: dict,
    filter_state: dict,
) -> None:
    st.title("A/B Experiment Analysis")
    st.markdown(
        '<p class="section-caption">Customer-level randomized free-delivery test (₹0 vs ₹25 night delivery fee) — Weeks 9–16</p>',
        unsafe_allow_html=True,
    )

    sel_cities = filter_state["cities"]
    sel_groups = filter_state["exp_groups"]
    wk_lo, wk_hi = filter_state["week_range"]

    ec = exp_city[exp_city["city"].isin(sel_cities) & exp_city["experiment_group"].isin(sel_groups)]
    ew = exp_weekly_city[
        exp_weekly_city["city"].isin(sel_cities)
        & exp_weekly_city["experiment_group"].isin(sel_groups)
        & exp_weekly_city["week_num"].between(max(wk_lo, 9), max(wk_hi, 9))
    ]

    if ec.empty:
        st.warning("No experiment data matches the selected city / group filters.")
        return

    # Aggregate dynamically by selected cities
    grp = ec.groupby("experiment_group", as_index=False).agg(
        assigned_users=("assigned_users", "sum"),
        converted_users=("converted_users", "sum"),
        night_orders=("night_orders", "sum"),
        night_gmv=("night_gmv", "sum"),
        night_cm=("night_cm", "sum"),
    )
    grp["conv_pct"] = 100.0 * grp["converted_users"] / grp["assigned_users"]
    grp["orders_per_user"] = grp["night_orders"] / grp["assigned_users"]
    grp["aov"] = grp["night_gmv"] / grp["night_orders"].replace(0, pd.NA)
    grp["cm_per_order"] = grp["night_cm"] / grp["night_orders"].replace(0, pd.NA)

    treat = grp[grp["experiment_group"] == "free_delivery"]
    ctrl = grp[grp["experiment_group"] == "control"]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_card("Treatment Users", f"{int(treat['assigned_users'].sum()):,}" if not treat.empty else "0", "free_delivery (₹0 fee)")
    with k2:
        kpi_card("Control Users", f"{int(ctrl['assigned_users'].sum()):,}" if not ctrl.empty else "0", "control (₹25 fee)")
    with k3:
        if not treat.empty and not ctrl.empty:
            t_freq = float(treat["orders_per_user"].iloc[0])
            c_freq = float(ctrl["orders_per_user"].iloc[0])
            lift = (t_freq - c_freq) / c_freq * 100 if c_freq else 0.0
            kpi_card("Frequency Lift", f"{lift:+.2f}%", f"{t_freq:.4f} vs {c_freq:.4f} orders/user", "pos" if lift > 0 else "neg")
        else:
            kpi_card("Frequency Lift", "N/A", "Select both groups")
    with k4:
        if not treat.empty and not ctrl.empty:
            t_cm = float(treat["cm_per_order"].iloc[0])
            c_cm = float(ctrl["cm_per_order"].iloc[0])
            kpi_card("Night CM/Ord (T vs C)", f"₹{t_cm:,.1f} vs ₹{c_cm:,.1f}", f"Delta: ₹{t_cm - c_cm:+,.2f}/order", "neg" if t_cm < c_cm else "pos")
        else:
            kpi_card("Night CM/Ord", "N/A", "Select both groups")

    # Statistical results table (full 42,000 cohort with bootstrap CIs and p-values)
    st.subheader("Primary Hypothesis Tests & 95% Confidence Intervals (Full Cohort, n = 42,000)")
    st.caption("All tests treat the customer — NOT individual orders — as the unit of randomization.")
    fmt_metrics = exp_metrics.copy()
    for c in ["treatment", "control", "abs_diff", "rel_lift_pct", "ci_low", "ci_high"]:
        fmt_metrics[c] = fmt_metrics[c].round(4)
    fmt_metrics["p_value"] = fmt_metrics["p_value"].map(lambda v: "< 0.0001" if v < 0.0001 else f"{v:.4f}")
    st.dataframe(fmt_metrics, width="stretch", hide_index=True)

    # Charts: Conversion & Frequency comparison
    c_left, c_right = st.columns(2)
    color_map = {"free_delivery": COLORS["blue"], "control": COLORS["slate"]}
    with c_left:
        fig_conv = px.bar(
            grp,
            x="experiment_group",
            y="conv_pct",
            color="experiment_group",
            color_discrete_map=color_map,
            text=grp["conv_pct"].map(lambda v: f"{v:.2f}%"),
        )
        fig_conv.update_traces(textposition="outside", showlegend=False)
        st.plotly_chart(apply_theme(fig_conv, "Night Conversion Rate (% of Assigned Users)", "Conversion (%)", ""), width="stretch")
    with c_right:
        fig_freq = px.bar(
            grp,
            x="experiment_group",
            y="orders_per_user",
            color="experiment_group",
            color_discrete_map=color_map,
            text=grp["orders_per_user"].map(lambda v: f"{v:.4f}"),
        )
        fig_freq.update_traces(textposition="outside", showlegend=False)
        st.plotly_chart(apply_theme(fig_freq, "Night Orders per Assigned User", "Orders / User", ""), width="stretch")

    # Weekly novelty effect (filtered dynamically!)
    st.subheader("Weekly Novelty Analysis (Weeks 9–16)")
    if not ew.empty and {"free_delivery", "control"}.issubset(set(ew["experiment_group"].unique())):
        wk_agg = ew.groupby(["week_num", "experiment_group"], as_index=False).agg(
            assigned_users=("assigned_users", "sum"),
            night_orders=("night_orders", "sum"),
            converted_users=("converted_users", "sum"),
        )
        wk_agg["orders_per_user"] = wk_agg["night_orders"] / wk_agg["assigned_users"]
        piv = wk_agg.pivot(index="week_num", columns="experiment_group", values="orders_per_user").reset_index()
        piv["freq_lift_pct"] = (piv["free_delivery"] - piv["control"]) / piv["control"] * 100.0

        w1, w2 = st.columns(2)
        with w1:
            fig_wf = px.line(
                wk_agg,
                x="week_num",
                y="orders_per_user",
                color="experiment_group",
                color_discrete_map=color_map,
                markers=True,
            )
            st.plotly_chart(apply_theme(fig_wf, "Weekly Night Orders per Assigned User", "Orders / User", "Week Number"), width="stretch")
        with w2:
            st.plotly_chart(weekly_lift_chart(piv), width="stretch")

        trend_info = summary.get("experiment", {}).get("novelty_trend", {})
        if trend_info:
            st.caption(
                f"Full-cohort linear trend on weekly lift: slope = {trend_info.get('slope_pct_pts_per_week', 0):+.2f} percentage points/week, "
                f"R² = {trend_info.get('r_squared', 0):.3f}, p = {trend_info.get('p_value', 1):.4f}."
            )
    else:
        st.info("Select both 'free_delivery' and 'control' groups to view weekly lift.")

    with st.expander("Randomization & Sample Ratio Mismatch (SRM) Balance Checks"):
        st.dataframe(exp_balance, width="stretch", hide_index=True)
