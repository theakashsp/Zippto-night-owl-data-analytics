"""Zippto Night Owl Analytics — Main Streamlit Application Entry Point.

A modern SaaS BI platform built for India AI Open Round 2.
Run locally:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.components import (
    load_dashboard_data,
    load_summary_json,
    render_global_filters,
)
from dashboard.navigation import (
    FILTER_CONFIG,
    render_sidebar_brand,
    render_sidebar_footer,
    render_sidebar_navigation,
)
from dashboard.views import (
    ask_the_data,
    bonus_intelligence,
    city_performance,
    executive_overview,
    experiment_analysis,
    methodology_quality,
    night_day_analysis,
)
from dashboard.theme import inject_design_system

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_design_system()


def main() -> None:
    render_sidebar_brand()
    page_key = render_sidebar_navigation()

    with st.spinner("Loading verified analytics warehouse..."):
        data = load_dashboard_data()
        summary = load_summary_json()

    # Context-aware global filters (hide irrelevant filters on Trust Center)
    flt_cfg = FILTER_CONFIG.get(page_key)
    if flt_cfg is not None:
        st.sidebar.divider()
        filtered_df, filter_state = render_global_filters(data["cube"], **flt_cfg)
    else:
        filtered_df = data["cube"][data["cube"]["is_post_launch"]].copy()
        filter_state = {
            "post_launch_only": True,
            "date_range": (filtered_df["order_date_ist"].min().date(), filtered_df["order_date_ist"].max().date()),
            "week_range": (9, 16),
            "cities": sorted(filtered_df["city"].unique().tolist()),
            "periods": ["Night", "Day"],
            "hour_range": (0, 23),
            "exp_groups": ["free_delivery", "control"],
        }

    render_sidebar_footer()

    # Route cleanly across all 7 SaaS BI pages
    if page_key == "overview":
        executive_overview.render(filtered_df, summary, filter_state)
    elif page_key == "night_day":
        night_day_analysis.render(filtered_df, data["store_nights"], filter_state)
    elif page_key == "cities":
        city_performance.render(filtered_df, filter_state)
    elif page_key == "experiment":
        experiment_analysis.render(
            data["exp_city"],
            data["exp_weekly_city"],
            data["exp_balance"],
            data["exp_metrics"],
            summary,
            filter_state,
        )
    elif page_key == "bonus":
        bonus_intelligence.render(filtered_df, data, summary, filter_state)
    elif page_key == "ask":
        ask_the_data.render(data, summary, filter_state)
    elif page_key == "quality":
        methodology_quality.render(data, summary)


if __name__ == "__main__":
    main()
