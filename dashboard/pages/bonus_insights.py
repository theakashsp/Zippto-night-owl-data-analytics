"""Bonus Page: Daytime Spillover, 4-Week Night Demand Forecast, & Safe Ask the Data."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import get_ask_data_connection, kpi_card
from src.config import COLORS
from src.visualizations import apply_theme


def _run_cloud_safe_question(question: str, data: dict) -> dict:
    """Safe predefined read-only DuckDB queries against aggregate cubes (no PII, no destructive SQL)."""
    con = get_ask_data_connection(data)
    q = question.strip().lower()

    if any(k in q for k in ["lose", "losing", "worst", "most negative"]):
        title = "Which city loses the most money at night?"
        sql = """
            SELECT city,
                   SUM(orders) AS night_orders,
                   ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_night_order_inr,
                   ROUND(SUM(contribution_margin), 2) AS total_night_cm_inr
            FROM agg_orders_cube
            WHERE is_post_launch AND is_night
            GROUP BY city
            ORDER BY cm_per_night_order_inr ASC
        """
    elif any(k in q for k in ["hour", "best", "highest", "profitable"]):
        title = "Which hour has the highest contribution margin?"
        sql = """
            SELECT hour_ist, period,
                   SUM(orders) AS orders,
                   ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
                   ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr,
                   ROUND(100.0 * SUM(on_time_orders) / SUM(orders), 2) AS on_time_pct
            FROM agg_orders_cube
            WHERE is_post_launch
            GROUP BY hour_ist, period
            ORDER BY cm_per_order_inr DESC
        """
    elif any(k in q for k in ["aov", "basket", "average order"]):
        title = "How does night AOV compare with day AOV?"
        sql = """
            SELECT period,
                   SUM(orders) AS delivered_orders,
                   ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
                   ROUND(SUM(discount) / SUM(orders), 2) AS avg_discount_inr,
                   ROUND(100.0 * SUM(refunded_gmv) / SUM(gross_gmv), 2) AS refund_rate_pct
            FROM agg_orders_cube
            WHERE is_post_launch
            GROUP BY period
            ORDER BY period DESC
        """
    elif any(k in q for k in ["free", "experiment", "frequency", "lift", "control", "treatment"]):
        title = "Does free delivery increase night-order frequency?"
        sql = """
            SELECT experiment_group,
                   SUM(assigned_users) AS assigned_users,
                   SUM(converted_users) AS converted_users,
                   ROUND(100.0 * SUM(converted_users) / SUM(assigned_users), 2) AS conversion_pct,
                   SUM(night_orders) AS total_night_orders,
                   ROUND(1.0 * SUM(night_orders) / SUM(assigned_users), 4) AS night_orders_per_user
            FROM agg_experiment_city
            GROUP BY experiment_group
            ORDER BY experiment_group DESC
        """
    elif any(k in q for k in ["refund", "return"]):
        title = "How do refund rates compare by city and period?"
        sql = """
            SELECT city, period,
                   SUM(orders) AS orders,
                   ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
                   ROUND(100.0 * SUM(refunded_gmv) / SUM(gross_gmv), 2) AS refund_rate_gmv_pct
            FROM agg_orders_cube
            WHERE is_post_launch
            GROUP BY city, period
            ORDER BY refund_rate_gmv_pct DESC
        """
    else:
        title = "Which city loses the most money at night?"
        sql = """
            SELECT city,
                   SUM(orders) AS night_orders,
                   ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_night_order_inr,
                   ROUND(SUM(contribution_margin), 2) AS total_night_cm_inr
            FROM agg_orders_cube
            WHERE is_post_launch AND is_night
            GROUP BY city
            ORDER BY cm_per_night_order_inr ASC
        """
    df = con.execute(sql).fetchdf()
    con.close()
    return {"title": title, "sql": sql.strip(), "data": df}


def render(data: dict, summary: dict) -> None:
    st.title("Bonus Analytics & Ask the Data")
    st.markdown(
        '<p class="section-caption">Daytime spillover analysis, 4-week night demand forecast, and safe SQL-backed natural-language Q&A</p>',
        unsafe_allow_html=True,
    )

    tab_a, tab_b, tab_c = st.tabs(["Ask the Data", "4-Week Demand Forecast", "Daytime Spillover (Bonus A)"])

    with tab_c:
        st.subheader("Do Night Users Order More During the Day?")
        ba = summary.get("bonus_a", {})
        st.dataframe(data["bonus_a"], width="stretch", hide_index=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            kpi_card("Post-Launch Day Diff", f"{ba.get('day_orders_diff', 0):+.2f} ord/user", f"p = {ba.get('day_orders_p_value', 1):.4f}")
        with c2:
            kpi_card("Pre-Launch Baseline Diff", f"{ba.get('pre_orders_diff', 0):+.2f} ord/user", "Shows strong selection bias!")
        with c3:
            kpi_card("Diff-in-Diff (Causal Proxy)", f"{ba.get('did_diff', 0):+.3f} ord/user", f"p = {ba.get('did_p_value', 1):.4f}")
        st.info(
            "Night buyers ALREADY ordered heavily before launch (selection bias). Comparing their raw post-launch daytime orders "
            "overstates the causal effect of night delivery. Use Difference-in-Differences and the randomized experiment arm "
            f"(free_delivery vs control daytime orders: {ba.get('exp_day_orders_treat', 0):.3f} vs {ba.get('exp_day_orders_ctrl', 0):.3f}, p = {ba.get('exp_day_orders_p_value', 1):.4f}) "
            "for causal grounding."
        )

    with tab_b:
        st.subheader("4-Week Night Order Forecast (OLS Trend + Day-of-Week Seasonality)")
        bm = summary.get("bonus_b", {}).get("metrics", {})
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            kpi_card("Holdout MAE", f"{bm.get('mae', 0):.1f}", f"vs naive seasonal: {bm.get('naive_seasonal_mae', 0):.1f}")
        with k2:
            kpi_card("Holdout MAPE", f"{bm.get('mape_pct', 0):.2f}%", "14-day chronological test split")
        with k3:
            kpi_card("Daily Trend Slope", f"{bm.get('daily_trend_slope', 0):+.2f}", "orders / day")
        with k4:
            kpi_card("Next 28-Day Forecast", f"{bm.get('forecast_28d_total', 0):,.0f}", f"Avg {bm.get('forecast_28d_daily_avg', 0):.1f} / night")

        hist = data["bonus_b_hist"].copy()
        fcst = data["bonus_b_fcst"].copy()
        hist["ds"] = pd.to_datetime(hist["ds"])
        fcst["ds"] = pd.to_datetime(fcst["ds"])

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist["ds"], y=hist["y"], mode="lines+markers", name="Actual Night Orders", line=dict(color=COLORS["navy"])))
        fig.add_trace(go.Scatter(x=hist["ds"], y=hist["fitted"], mode="lines", name="Fitted Trend+Seasonality", line=dict(color=COLORS["blue"], dash="dot")))
        fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["y"], mode="lines+markers", name="4-Week Forecast", line=dict(color=COLORS["green"], width=2.5)))
        fig.add_trace(
            go.Scatter(
                x=pd.concat([fcst["ds"], fcst["ds"][::-1]]),
                y=pd.concat([fcst["ci_high"], fcst["ci_low"][::-1]]),
                fill="toself",
                fillcolor="rgba(22, 163, 74, 0.14)",
                line=dict(color="rgba(255,255,255,0)"),
                name="95% Prediction Interval",
            )
        )
        st.plotly_chart(apply_theme(fig, "Daily Night Orders: Historical Actuals & 28-Day Forecast", "Orders / Night", "Date (IST)"), width="stretch")

    with tab_a:
        st.subheader("Ask the Data (Safe Predefined Read-Only SQL)")
        st.caption("Select a quick prompt or type a question. Only validated read-only SELECT templates are executed.")
        presets = [
            "Which city loses the most money at night?",
            "Which hour has the highest contribution margin?",
            "How does night AOV compare with day AOV?",
            "Does free delivery increase night-order frequency?",
            "How do refund rates compare by city and period?",
        ]
        selected_preset = st.selectbox("Quick questions", presets)
        custom_q = st.text_input("Or type your own question:", value=selected_preset)
        if st.button("Run Query", type="primary"):
            res = _run_cloud_safe_question(custom_q, data)
            st.success(f"Matched validated query: **{res['title']}**")
            st.dataframe(res["data"], width="stretch", hide_index=True)
            with st.expander("View executed SQL"):
                st.code(res["sql"], language="sql")
