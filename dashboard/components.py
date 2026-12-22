"""Reusable SaaS UI components, cached data loaders, and global filter engine."""

from __future__ import annotations

import json
from typing import Dict, List, Tuple

import duckdb
import pandas as pd
import streamlit as st

from dashboard.theme import PALETTE
from src.config import CANONICAL_CITIES, PROCESSED_DATA_DIR, SUMMARY_METRICS_JSON

# Canonical hour bands used across Global Filters & Night vs Day Analysis
HOUR_BANDS: Dict[str, Tuple[int, int]] = {
    "00:00–01:00": (0, 0),
    "01:00–02:00": (1, 1),
    "02:00–03:00": (2, 2),
    "03:00–04:00": (3, 3),
    "04:00–08:00": (4, 7),
    "08:00–12:00": (8, 11),
    "12:00–16:00": (12, 15),
    "16:00–20:00": (16, 19),
    "20:00–24:00": (20, 23),
}


def page_header(title: str, subtitle: str, badge_text: str = "") -> None:
    """Render a consistent enterprise SaaS page header with optional period pill."""
    badge_html = f'<div class="period-badge">{badge_text}</div>' if badge_text else ""
    st.markdown(
        f"""
        <div class="page-hdr">
            <div>
                <h1 class="page-hdr-title">{title}</h1>
                <p class="page-hdr-sub">{subtitle}</p>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(
    label: str,
    value: str,
    sub: str = "",
    tone: str = "neutral",
    icon: str = "•",
) -> None:
    """Render a modern SaaS KPI card with icon, metric value, subtext, and tone."""
    tone_cls = tone if tone in ("pos", "neg", "warn", "sec") else ""
    sub_html = f'<div class="z-kpi-sub">{sub}</div>' if sub else ""
    st.markdown(
        f"""
        <div class="z-kpi">
            <div class="z-kpi-top">
                <div class="z-kpi-title">{label}</div>
                <div class="z-kpi-icon {tone_cls}">{icon}</div>
            </div>
            <div class="z-kpi-val {tone_cls}">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def badge_html(text: str, tone: str = "neutral") -> str:
    """Return inline HTML badge pill."""
    return f'<span class="z-badge {tone}">{text}</span>'


def callout(body_html: str, tone: str = "info") -> None:
    """Render a clean left-accent insight/status banner."""
    cls = tone if tone in ("pos", "neg", "warn", "sec") else ""
    st.markdown(f'<div class="z-callout {cls}">{body_html}</div>', unsafe_allow_html=True)


def fmt_inr(val: float, decimals: int = 0) -> str:
    """Format Indian Rupee amounts cleanly (Cr / L / exact)."""
    sign = "−" if val < 0 else ""
    abs_v = abs(float(val))
    if abs_v >= 1e7:
        return f"{sign}₹{abs_v / 1e7:.2f} Cr"
    if abs_v >= 1e5:
        return f"{sign}₹{abs_v / 1e5:.2f} L"
    return f"{sign}₹{abs_v:,.{decimals}f}"


def fmt_inr_exact(val: float, decimals: int = 2) -> str:
    """Format exact INR with proper minus sign."""
    sign = "−" if val < 0 else ""
    return f"{sign}₹{abs(float(val)):,.{decimals}f}"


def hours_from_bands(selected_bands: List[str]) -> List[int]:
    """Expand list of hour-band labels into sorted integer hours (0..23)."""
    hrs: set[int] = set()
    for b in selected_bands:
        if b in HOUR_BANDS:
            lo, hi = HOUR_BANDS[b]
            hrs.update(range(lo, hi + 1))
    return sorted(hrs)


@st.cache_data(show_spinner=False)
def load_dashboard_data() -> Dict[str, pd.DataFrame]:
    """Load compact anonymized aggregate parquet/CSV cubes (Streamlit Cloud safe)."""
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


def _init_filter_defaults(cube: pd.DataFrame) -> None:
    min_dt = cube["order_date_ist"].min().date()
    max_dt = cube["order_date_ist"].max().date()
    launch_dt = pd.Timestamp("2026-09-28").date()
    defaults = {
        "flt_post_launch": True,
        "flt_date_range": (launch_dt, max_dt),
        "flt_date_input": (launch_dt, max_dt),
        "flt_cities": list(CANONICAL_CITIES),
        "flt_periods": ["Night", "Day"],
        "flt_bands": list(HOUR_BANDS.keys()),
        "flt_exp_groups": ["free_delivery", "control"],
        "_min_dt": min_dt,
        "_max_dt": max_dt,
        "_launch_dt": launch_dt,
        "_filters_just_reset": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def reset_global_filters() -> None:
    """Reset ALL global sidebar & local view filters to clean post-launch defaults."""
    default_dates = (st.session_state["_launch_dt"], st.session_state["_max_dt"])
    st.session_state["flt_post_launch"] = True
    st.session_state["flt_date_range"] = default_dates
    st.session_state["flt_date_input"] = default_dates
    st.session_state["flt_cities"] = list(CANONICAL_CITIES)
    st.session_state["flt_periods"] = ["Night", "Day"]
    st.session_state["flt_bands"] = list(HOUR_BANDS.keys())
    st.session_state["flt_exp_groups"] = ["free_delivery", "control"]
    # Also reset local quick hour-band selector on Night vs Day Analysis if present
    if "nd_band_focus" in st.session_state:
        st.session_state["nd_band_focus"] = "All Filtered Hours"
    # Bump widget generation counter so Streamlit Cloud cleanly remounts inputs
    st.session_state["_filters_just_reset"] = True


def render_global_filters(
    cube: pd.DataFrame,
    show_period: bool = True,
    show_hour_bands: bool = True,
    show_exp_group: bool = True,
    show_cities: bool = True,
) -> Tuple[pd.DataFrame, dict]:
    """Render context-aware sidebar filters with a reliable Reset Filters button."""
    _init_filter_defaults(cube)
    min_dt = st.session_state["_min_dt"]
    max_dt = st.session_state["_max_dt"]
    launch_dt = st.session_state["_launch_dt"]

    st.sidebar.markdown('<div class="sb-section-label">Global Filters</div>', unsafe_allow_html=True)

    if st.session_state.pop("_filters_just_reset", False):
        st.sidebar.success("Filters reset to defaults.", icon="✅")

    post_launch_only = st.sidebar.toggle(
        "Since Launch (Sep 28+)",
        key="flt_post_launch",
        help="Night Owl launched on 28 Sep 2026 (Week 9).",
    )

    eff_min = launch_dt if post_launch_only else min_dt
    # Clamp stored date range safely before rendering date_input (never pass value= with key=)
    raw_cur = st.session_state.get("flt_date_input", (eff_min, max_dt))
    if isinstance(raw_cur, (list, tuple)) and len(raw_cur) == 2:
        c_start, c_end = raw_cur
    elif isinstance(raw_cur, (list, tuple)) and len(raw_cur) == 1:
        c_start = c_end = raw_cur[0]
    else:
        c_start = c_end = raw_cur
    clamped_start = max(min(c_start, max_dt), eff_min)
    clamped_end = max(min(c_end, max_dt), clamped_start)
    if (c_start, c_end) != (clamped_start, clamped_end):
        st.session_state["flt_date_input"] = (clamped_start, clamped_end)
        st.session_state["flt_date_range"] = (clamped_start, clamped_end)

    picked_dates = st.sidebar.date_input(
        "Date Range (IST)",
        min_value=eff_min,
        max_value=max_dt,
        key="flt_date_input",
    )
    if isinstance(picked_dates, (list, tuple)) and len(picked_dates) == 2:
        start_dt, end_dt = picked_dates
        st.session_state["flt_date_range"] = (start_dt, end_dt)
    elif isinstance(picked_dates, (list, tuple)) and len(picked_dates) == 1:
        start_dt = end_dt = picked_dates[0]
    else:
        start_dt, end_dt = st.session_state["flt_date_range"]

    cities = (
        st.sidebar.multiselect("City", options=list(CANONICAL_CITIES), key="flt_cities")
        if show_cities
        else list(CANONICAL_CITIES)
    )

    periods = (
        st.sidebar.multiselect("Period", options=["Night", "Day"], key="flt_periods")
        if show_period
        else ["Night", "Day"]
    )

    selected_bands = (
        st.sidebar.multiselect("Hour Band (IST)", options=list(HOUR_BANDS.keys()), key="flt_bands")
        if show_hour_bands
        else list(HOUR_BANDS.keys())
    )
    allowed_hours = hours_from_bands(selected_bands) if selected_bands else []

    exp_groups = (
        st.sidebar.multiselect("Experiment Group", options=["free_delivery", "control"], key="flt_exp_groups")
        if show_exp_group
        else ["free_delivery", "control"]
    )

    st.sidebar.button("↺ Reset Filters", on_click=reset_global_filters, width="stretch", key="btn_reset_filters")

    # Apply filters safely
    dt_series = cube["order_date_ist"].dt.date
    filtered = cube[
        (dt_series >= start_dt)
        & (dt_series <= end_dt)
        & cube["city"].isin(cities)
        & cube["period"].isin(periods)
        & cube["hour_ist"].isin(allowed_hours)
        & cube["experiment_group"].isin(exp_groups)
    ].copy()
    if post_launch_only:
        filtered = filtered[filtered["is_post_launch"]].copy()

    # Derive week & hour bounds for backward compatibility with Ask the Data SQL builder
    wk_lo = int(filtered["week_num"].min()) if not filtered.empty else (9 if post_launch_only else 1)
    wk_hi = int(filtered["week_num"].max()) if not filtered.empty else 16
    hr_lo = min(allowed_hours) if allowed_hours else 0
    hr_hi = max(allowed_hours) if allowed_hours else 23

    state = {
        "post_launch_only": post_launch_only,
        "date_range": (start_dt, end_dt),
        "week_range": (wk_lo, wk_hi),
        "cities": cities,
        "periods": periods,
        "hour_bands": selected_bands,
        "allowed_hours": allowed_hours,
        "hour_range": (hr_lo, hr_hi),
        "exp_groups": exp_groups,
    }
    return filtered, state


def format_period_badge(filter_state: dict) -> str:
    """Create concise reporting-period pill label for page headers."""
    s_dt, e_dt = filter_state["date_range"]
    city_txt = "All 4 cities" if len(filter_state["cities"]) == 4 else f"{len(filter_state['cities'])} cities"
    return f"📅 {s_dt.strftime('%d %b')} – {e_dt.strftime('%d %b %Y')} • {city_txt}"


def get_ask_data_connection(data: Dict[str, pd.DataFrame]) -> duckdb.DuckDBPyConnection:
    """Isolated read-only in-memory DuckDB connection backed by anonymized cubes."""
    con = duckdb.connect(database=":memory:")
    con.register("agg_orders_cube", data["cube"])
    con.register("agg_store_nights", data["store_nights"])
    con.register("agg_experiment_city", data["exp_city"])
    return con
