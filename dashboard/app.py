"""Zippto Night Owl — Main Streamlit Dashboard Entry Point.

Run locally from project root:
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure project root is importable on Streamlit Cloud and locally
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.components import (
    inject_custom_css,
    load_dashboard_data,
    load_summary_json,
    render_global_filters,
)
from dashboard.pages import (
    bonus_insights,
    city_performance,
    executive_overview,
    experiment_analysis,
    night_day_analysis,
)

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()


def main() -> None:
    st.sidebar.markdown("## 🦉 Zippto Night Owl")
    st.sidebar.caption("India AI Open • Round 2 Analytics")

    page = st.sidebar.radio(
        "Navigate",
        options=[
            "Executive Overview",
            "Night vs Day Analysis",
            "City Performance",
            "Experiment Analysis",
            "Bonus & Ask the Data",
        ],
    )
    st.sidebar.divider()

    data = load_dashboard_data()
    summary = load_summary_json()
    filtered_df, filter_state = render_global_filters(data["cube"])

    st.sidebar.divider()
    st.sidebar.caption(
        "**Data source:** Cleaned DuckDB pipeline (16 weeks, 3 Aug–22 Nov 2026 IST). "
        "Zero raw PII stored in this dashboard."
    )

    if page == "Executive Overview":
        executive_overview.render(filtered_df, summary, filter_state)
    elif page == "Night vs Day Analysis":
        night_day_analysis.render(filtered_df, data["store_nights"], filter_state)
    elif page == "City Performance":
        city_performance.render(filtered_df, filter_state)
    elif page == "Experiment Analysis":
        experiment_analysis.render(
            data["exp_city"],
            data["exp_weekly_city"],
            data["exp_balance"],
            data["exp_metrics"],
            data["exp_weekly_novelty"],
            summary,
            filter_state,
        )
    elif page == "Bonus & Ask the Data":
        bonus_insights.render(data, summary, filter_state)


if __name__ == "__main__":
    main()
