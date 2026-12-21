"""Shared UI components, styling, data loaders, and global filter bar for Streamlit."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Tuple

import duckdb
import pandas as pd
import streamlit as st

from src.config import (
    CANONICAL_CITIES,
    COLORS,
    DUCKDB_PATH,
    PROCESSED_DATA_DIR,
    SUMMARY_METRICS_JSON,
)


def inject_custom_css() -> None:
    """Apply clean corporate white/navy/blue analytics dashboard styling."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {COLORS['bg']};
            color: {COLORS['navy']};
            font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
        }}
        h1, h2, h3 {{
            color: {COLORS['navy']} !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em;
        }}
        [data-testid="stSidebar"] {{
            background-color: #FFFFFF;
            border-right: 1px solid {COLORS['border']};
        }}
        .kpi-card {{
            background: {COLORS['card']};
            border: 1px solid {COLORS['border']};
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 1px 3px rgba(15, 30, 54, 0.05);
            margin-bottom: 10px;
        }}
        .kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {COLORS['slate']};
            margin-bottom: 6px;
        }}
        .kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {COLORS['navy']};
            line-height: 1.15;
        }}
        .kpi-sub {{
            font-size: 0.78rem;
            margin-top: 6px;
            color: {COLORS['slate']};
        }}
        .kpi-pos {{ color: {COLORS['green']} !important; }}
        .kpi-neg {{ color: {COLORS['red']} !important; }}
        .callout-box {{
            background: #FFFFFF;
            border-left: 4px solid {COLORS['blue']};
            border-top: 1px solid {COLORS['border']};
            border-right: 1px solid {COLORS['border']};
            border-bottom: 1px solid {COLORS['border']};
            border-radius: 8px;
            padding: 14px 18px;
            margin: 12px 0;
        }}
        .callout-red {{
            border-left-color: {COLORS['red']};
            background: #FEF2F2;
        }}
        .callout-green {{
            border-left-color: {COLORS['green']};
            background: #F0FDF4;
        }}
        .section-caption {{
            color: {COLORS['slate']};
            font-size: 0.88rem;
            margin-top: -8px;
            margin-bottom: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, sub: str = "", tone: str = "neutral") -> None:
    """Render a styled corporate KPI card."""
    cls = "kpi-pos" if tone == "pos" else ("kpi-neg" if tone == "neg" else "")
    sub_html = f'<div class="kpi-sub {cls}">{sub}</div>' if sub else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value {cls}">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def fmt_inr(val: float, decimals: int = 0) -> str:
    """Format Indian Rupee amounts cleanly."""
    sign = "-" if val < 0 else ""
    abs_v = abs(val)
    if abs_v >= 1e7:
        return f"{sign}₹{abs_v / 1e7:.2f} Cr"
    if abs_v >= 1e5:
        return f"{sign}₹{abs_v / 1e5:.2f} L"
    return f"{sign}₹{abs_v:,.{decimals}f}"


@st.cache_data(show_spinner=False)
def load_dashboard_data() -> Dict[str, pd.DataFrame]:
    """Load compact aggregate parquet/CSV cubes (works identically on Streamlit Cloud)."""
    cube_path = PROCESSED_DATA_DIR / "agg_orders_cube.parquet"
    if not cube_path.exists():
        raise FileNotFoundError(
            f"Aggregate data missing at {cube_path}. Run `python src/run_pipeline.py` first."
        )
    cube = pd.read_parquet(cube_path)
    cube["order_date_ist"] = pd.to_datetime(cube["order_date_ist"])
    return {
        "cube": cube,
        "exp_city": pd.read_parquet(PROCESSED_DATA_DIR / "agg_experiment_city.parquet"),
        "exp_weekly_city": pd.read_parquet(PROCESSED_DATA_DIR / "agg_experiment_weekly_city.parquet"),
        "store_nights": pd.read_parquet(PROCESSED_DATA_DIR / "agg_store_nights.parquet"),
        "exp_balance": pd.read_csv(PROCESSED_DATA_DIR / "agg_experiment_balance.csv"),
        "exp_metrics": pd.read_csv(PROCESSED_DATA_DIR / "agg_experiment_metrics.csv"),
        "exp_weekly_novelty": pd.read_csv(PROCESSED_DATA_DIR / "agg_experiment_weekly_novelty.csv"),
        "audit": pd.read_csv(PROCESSED_DATA_DIR / "agg_data_quality_audit.csv"),
        "bonus_a": pd.read_csv(PROCESSED_DATA_DIR / "agg_bonus_a_daytime.csv"),
        "bonus_b_hist": pd.read_csv(PROCESSED_DATA_DIR / "agg_bonus_b_history.csv"),
        "bonus_b_fcst": pd.read_csv(PROCESSED_DATA_DIR / "agg_bonus_b_forecast.csv"),
    }


@st.cache_data(show_spinner=False)
def load_summary_json() -> dict:
    """Load precomputed summary metrics JSON."""
    if not SUMMARY_METRICS_JSON.exists():
        return {}
    return json.loads(SUMMARY_METRICS_JSON.read_text(encoding="utf-8"))


def render_global_filters(cube: pd.DataFrame) -> Tuple[pd.DataFrame, dict]:
    """Render sidebar global filters and return (filtered_df, filter_state)."""
    st.sidebar.markdown("### Global Filters")
    st.sidebar.caption("Filters dynamically update KPIs and charts across pages.")

    post_launch_only = st.sidebar.toggle(
        "Since Launch only (Weeks 9–16)",
        value=True,
        help="Night delivery launched 28 Sep 2026 (Week 9). Toggle off to view all 16 weeks.",
    )

    cities = st.sidebar.multiselect(
        "City",
        options=list(CANONICAL_CITIES),
        default=list(CANONICAL_CITIES),
    )

    min_wk = 9 if post_launch_only else int(cube["week_num"].min())
    max_wk = int(cube["week_num"].max())
    week_range = st.sidebar.slider(
        "Week Range",
        min_value=min_wk,
        max_value=max_wk,
        value=(min_wk, max_wk),
    )

    period_choice = st.sidebar.multiselect(
        "Period (Night / Day)",
        options=["Night", "Day"],
        default=["Night", "Day"],
    )

    avail_hours = sorted(cube["hour_ist"].unique().tolist())
    hour_range = st.sidebar.select_slider(
        "Hour of Day (IST)",
        options=avail_hours,
        value=(min(avail_hours), max(avail_hours)),
        format_func=lambda h: f"{h:02d}:00",
    )

    exp_groups = st.sidebar.multiselect(
        "Experiment Group",
        options=["free_delivery", "control"],
        default=["free_delivery", "control"],
    )

    filtered = cube[
        cube["city"].isin(cities)
        & cube["week_num"].between(week_range[0], week_range[1])
        & cube["period"].isin(period_choice)
        & cube["hour_ist"].between(hour_range[0], hour_range[1])
        & cube["experiment_group"].isin(exp_groups)
    ].copy()

    if post_launch_only:
        filtered = filtered[filtered["is_post_launch"]].copy()

    state = {
        "post_launch_only": post_launch_only,
        "cities": cities,
        "week_range": week_range,
        "periods": period_choice,
        "hour_range": hour_range,
        "exp_groups": exp_groups,
    }
    return filtered, state


def get_ask_data_connection(data: Dict[str, pd.DataFrame]) -> duckdb.DuckDBPyConnection:
    """Provide a safe read-only in-memory DuckDB connection backed by aggregate tables
    (works on Streamlit Cloud without raw PII).
    """
    con = duckdb.connect(database=":memory:")
    con.register("agg_orders_cube", data["cube"])
    con.register("agg_store_nights", data["store_nights"])
    con.register("agg_experiment_city", data["exp_city"])
    return con
