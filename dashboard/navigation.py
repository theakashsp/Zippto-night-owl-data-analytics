"""Premium dark-navy sidebar branding and 7-page navigation registry."""

from __future__ import annotations

import streamlit as st

NAV_ITEMS = [
    ("overview", "📊  Executive Overview"),
    ("night_day", "🌙  Night vs Day Analysis"),
    ("cities", "🏙️  City Performance"),
    ("experiment", "🧪  Experiment Analysis"),
    ("bonus", "🚀  Bonus Intelligence"),
    ("ask", "💬  Ask the Data"),
    ("quality", "🛡️  Methodology & Data Quality"),
]

# Pages where global sidebar order filters are relevant
FILTER_CONFIG = {
    "overview": dict(show_cities=True, show_period=True, show_hour_bands=True, show_exp_group=True),
    "night_day": dict(show_cities=True, show_period=True, show_hour_bands=True, show_exp_group=True),
    "cities": dict(show_cities=True, show_period=True, show_hour_bands=True, show_exp_group=True),
    "experiment": dict(show_cities=True, show_period=False, show_hour_bands=False, show_exp_group=True),
    "bonus": dict(show_cities=True, show_period=True, show_hour_bands=True, show_exp_group=True),
    "ask": dict(show_cities=True, show_period=True, show_hour_bands=True, show_exp_group=True),
    "quality": None,  # Trust Center always shows the full audited pipeline metrics
}


def render_sidebar_brand() -> None:
    """Render Zippto Night Owl Analytics brand block at the top of the sidebar."""
    st.sidebar.markdown(
        """
        <div class="sb-brand">
            <div class="sb-brand-row">
                <div class="sb-logo">Z</div>
                <div>
                    <div class="sb-title">ZIPPTO</div>
                    <div class="sb-sub">Night Owl Analytics</div>
                </div>
            </div>
            <div class="sb-meta">
                <span>India AI Open | Round 2</span>
                <span class="sb-pill">v2.0</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_navigation() -> str:
    """Render single clean navigation menu and return selected page key."""
    st.sidebar.markdown('<div class="sb-section-label">Navigation</div>', unsafe_allow_html=True)
    labels = [label for _, label in NAV_ITEMS]
    key_by_label = {label: key for key, label in NAV_ITEMS}
    selected_label = st.sidebar.radio(
        "Navigation",
        options=labels,
        label_visibility="collapsed",
        key="nav_page_radio",
    )
    return key_by_label[selected_label]


def render_sidebar_footer() -> None:
    """Render compact provenance & version footer at bottom of sidebar."""
    st.sidebar.divider()
    st.sidebar.markdown(
        """
        <div style="font-size:0.7rem;color:#64748B;line-height:1.45;padding:0 4px;">
            <strong style="color:#94A3B8;">Turning Night-Time Delivery Data Into Smarter Business Decisions.</strong><br/>
            Verified DuckDB pipeline • Zero raw PII • IST (UTC+05:30)
        </div>
        """,
        unsafe_allow_html=True,
    )
