"""Bonus Page: Daytime Spillover, 4-Week Night Demand Forecast, & Safe Ask the Data."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import kpi_card
from src.bonus_analysis import ASK_THE_DATA_INTENTS, execute_ask_the_data
from src.config import COLORS
from src.visualizations import apply_theme


def render(data: dict, summary: dict, filter_state: dict | None = None) -> None:
    st.title("Bonus Analytics & Ask the Data")
    st.markdown(
        '<p class="section-caption">Daytime spillover analysis, 4-week night demand forecast, and validated read-only SQL Q&amp;A</p>',
        unsafe_allow_html=True,
    )

    tab_a, tab_b, tab_c = st.tabs(["Ask the Data", "4-Week Demand Forecast", "Daytime Spillover (Bonus A)"])

    with tab_a:
        st.subheader("Ask the Data (Validated Read-Only SQL)")
        st.caption(
            "Ask a natural-language question or pick a supported prompt below. "
            "Only predefined, single-statement read-only SELECT templates are executed against the cleaned dataset."
        )

        # Transparent scope control so sidebar filters never silently cause inconsistencies
        scope_choice = st.radio(
            "Data scope",
            options=[
                "Full cleaned post-launch dataset (matches Q1–Q12 & reports)",
                "Apply sidebar global filters",
            ],
            horizontal=True,
            help="Use 'Full cleaned post-launch dataset' to match the official report answers exactly, or apply sidebar filters to slice interactively.",
        )
        use_filters = scope_choice.startswith("Apply")

        presets = [intent["label"] for intent in ASK_THE_DATA_INTENTS]
        selected_preset = st.selectbox("Quick supported questions (15 validated queries)", presets)
        custom_q = st.text_input(
            "Or type your own question:",
            value=selected_preset,
            placeholder="e.g., Which city has the largest total night contribution loss?",
        )

        if st.button("Run Query", type="primary"):
            res = execute_ask_the_data(
                custom_q,
                data=data,
                summary=summary,
                filter_state=filter_state,
                use_filters=use_filters,
            )

            if res["status"] == "blocked":
                st.error(f"**{res['title']}** — {res['message']}")
            elif res["status"] == "unsupported":
                st.warning(f"**{res['title']}** — {res['message']}")
                with st.expander("View all 15 supported questions"):
                    for intent in ASK_THE_DATA_INTENTS:
                        st.markdown(f"- **[{intent['category']}]** {intent['label']}")
            else:
                st.success(f"Matched validated query: **{res['title']}**")
                if res["scope_note"]:
                    st.caption(f"Scope: {res['scope_note']}")

                if not res["data"].empty:
                    st.dataframe(res["data"], width="stretch", hide_index=True)
                    st.markdown(
                        f"""
                        <div class="callout-box">
                            <strong>Business Interpretation:</strong> {res['interpretation']}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    st.info("No rows match the current filter selection.")

                with st.expander("View executed read-only SQL"):
                    st.code(res["sql"], language="sql")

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
