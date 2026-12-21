"""Page 5: Bonus Intelligence — Night Simulator, Forecast, Daytime Spillover & Exports."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import callout, format_period_badge, kpi_card, page_header
from dashboard.features.night_simulator import render_night_simulator
from dashboard.features.report_exports import render_report_exports
from dashboard.theme import PALETTE, style_plotly


def render(filtered_df: pd.DataFrame, data: dict, summary: dict, filter_state: dict) -> None:
    page_header(
        "Bonus Intelligence",
        "Scenario simulation, 4-week demand forecasting, daytime spillover analysis, and downloadable business reports.",
        badge_text=format_period_badge(filter_state),
    )

    tab_sim, tab_fcst, tab_spill, tab_exp = st.tabs([
        "🎛️ Night Operations Simulator",
        "📈 4-Week Demand Forecast",
        "☀️ Daytime Spillover (Bonus A)",
        "📥 Download Reports",
    ])

    with tab_sim:
        render_night_simulator(summary)

    with tab_fcst:
        st.markdown("### 4-Week Night Order Forecast (OLS Trend + Day-of-Week Seasonality)")
        bm = summary.get("bonus_b", {}).get("metrics", {})
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            kpi_card("Holdout MAE", f"{bm.get('mae', 0):.1f}", f"vs naive lag-7: {bm.get('naive_seasonal_mae', 0):.1f}", "info", "📏")
        with k2:
            kpi_card("Holdout MAPE", f"{bm.get('mape_pct', 0):.2f}%", "14-day chronological split", "pos", "🎯")
        with k3:
            kpi_card("Daily Trend Slope", f"{bm.get('daily_trend_slope', 0):+.2f}", "orders / day", "warn", "📉")
        with k4:
            kpi_card("Next 28-Day Forecast", f"{bm.get('forecast_28d_total', 0):,.0f}", f"Avg {bm.get('forecast_28d_daily_avg', 0):.1f} / night", "sec", "🔮")

        hist = data["bonus_b_hist"].copy()
        fcst = data["bonus_b_fcst"].copy()
        hist["ds"] = pd.to_datetime(hist["ds"])
        fcst["ds"] = pd.to_datetime(fcst["ds"])

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist["ds"], y=hist["y"], mode="lines+markers", name="Actual Night Orders", line=dict(color=PALETTE["navy"], width=2)))
        fig.add_trace(go.Scatter(x=hist["ds"], y=hist["fitted"], mode="lines", name="Fitted Trend+Seasonality", line=dict(color=PALETTE["primary"], dash="dot", width=2)))
        fig.add_trace(go.Scatter(x=fcst["ds"], y=fcst["y"], mode="lines+markers", name="4-Week Forecast", line=dict(color=PALETTE["positive"], width=2.6)))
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
        st.plotly_chart(style_plotly(fig, "Daily Night Orders: Historical Actuals & 28-Day Forecast", "Orders / Night", "Date (IST)", height=340), width="stretch")

        callout(
            "<strong>Honest Model Evaluation:</strong> OLS linear trend + day-of-week dummies achieved "
            f"<strong>MAPE = {bm.get('mape_pct', 0):.2f}%</strong> (MAE = <strong>{bm.get('mae', 0):.2f}</strong>). "
            f"Note that a simple lag-7 seasonal naive baseline achieved lower MAE (<strong>{bm.get('naive_seasonal_mae', 0):.2f}</strong>) "
            "because the early free-delivery novelty decay flattened during the final two holdout weeks.",
            tone="info",
        )

    with tab_spill:
        st.markdown("### Do Night Users Order More During the Day?")
        ba = summary.get("bonus_a", {})
        st.dataframe(data["bonus_a"], width="stretch", hide_index=True)
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            kpi_card("Post-Launch Day Diff", f"{ba.get('day_orders_diff', 0):+.3f}", f"p = {ba.get('day_orders_p_value', 1):.3f} (not sig.)", "neutral", "📊")
        with c2:
            kpi_card("Pre-Launch Baseline Diff", f"{ba.get('pre_orders_diff', 0):+.3f}", f"p = {ba.get('pre_orders_p_value', 1):.3f}", "neutral", "🕰️")
        with c3:
            kpi_card("Diff-in-Diff Estimate", f"{ba.get('did_diff', 0):+.3f}", f"p = {ba.get('did_p_value', 1):.3f}", "warn", "⚖️")
        with c4:
            kpi_card("Randomized Arm Day Diff", f"{ba.get('exp_day_orders_treat', 0) - ba.get('exp_day_orders_ctrl', 0):+.3f}", f"p = {ba.get('exp_day_orders_p_value', 1):.3f} (not sig.)", "info", "🧪")

        callout(
            "<strong>No Evidence of Daytime Spillover:</strong> Raw post-launch daytime ordering is virtually identical "
            "between night buyers (<strong>3.439</strong>) and non-night buyers (<strong>3.437</strong>, <em>p</em> = 0.960). "
            "Both Difference-in-Differences and the randomized experiment check confirm that night subsidies are <strong>not</strong> "
            "repaid by incremental daytime orders.",
            tone="warn",
        )

    with tab_exp:
        render_report_exports(filtered_df, data["exp_metrics"], summary, format_period_badge(filter_state))
