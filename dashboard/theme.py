"""Centralized Zippto Night Owl Analytics Design System.

Inspired by modern enterprise SaaS BI platforms (Linear, Stripe, Vercel, Mixpanel)
with an original Zippto brand identity. Single source of truth for palette,
typography, CSS tokens, and Plotly styling.
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

PALETTE = {
    "primary": "#2563EB",
    "primary_soft": "#EFF6FF",
    "secondary": "#7C3AED",
    "secondary_soft": "#F5F3FF",
    "navy": "#111827",
    "sidebar": "#0F172A",
    "sidebar_hover": "#1E293B",
    "bg": "#F8FAFC",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "positive": "#16A34A",
    "positive_soft": "#F0FDF4",
    "positive_border": "#BBF7D0",
    "negative": "#DC2626",
    "negative_soft": "#FEF2F2",
    "negative_border": "#FECACA",
    "warning": "#F59E0B",
    "warning_soft": "#FFFBEB",
    "warning_border": "#FDE68A",
    "info_soft": "#EFF6FF",
    "info_border": "#BFDBFE",
    "text": "#1E293B",
    "muted": "#64748B",
}

PLOTLY_BASE_LAYOUT = dict(
    template="plotly_white",
    font=dict(family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", color=PALETTE["text"], size=12),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=36, r=20, t=52, b=36),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1,
        bgcolor="rgba(255,255,255,0)",
        font=dict(size=11, color=PALETTE["muted"]),
    ),
    hoverlabel=dict(
        bgcolor=PALETTE["navy"],
        font_size=12,
        font_family="Inter, Segoe UI, sans-serif",
        font_color="#FFFFFF",
        bordercolor=PALETTE["navy"],
    ),
    hovermode="x unified",
)


def style_plotly(
    fig: go.Figure,
    title: str = "",
    yaxis_title: str = "",
    xaxis_title: str = "",
    height: int | None = None,
) -> go.Figure:
    """Apply consistent Zippto SaaS BI styling to any Plotly figure."""
    layout_kwargs = dict(
        **PLOTLY_BASE_LAYOUT,
        yaxis_title=yaxis_title,
        xaxis_title=xaxis_title,
    )
    if title:
        layout_kwargs["title"] = dict(
            text=title,
            font=dict(size=14, color=PALETTE["navy"]),
            x=0.01,
            xanchor="left",
        )
    if height is not None:
        layout_kwargs["height"] = height
    fig.update_layout(**layout_kwargs)
    fig.update_xaxes(
        showgrid=False,
        linecolor=PALETTE["border"],
        tickfont=dict(color=PALETTE["muted"], size=11),
        title_font=dict(color=PALETTE["muted"], size=11),
    )
    fig.update_yaxes(
        gridcolor="#F1F5F9",
        zerolinecolor=PALETTE["border_strong"],
        tickfont=dict(color=PALETTE["muted"], size=11),
        title_font=dict(color=PALETTE["muted"], size=11),
    )
    return fig


def inject_design_system() -> None:
    """Inject centralized CSS for the entire Zippto Night Owl Analytics platform."""
    p = PALETTE
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        /* Global Canvas */
        .stApp {{
            background-color: {p['bg']};
            color: {p['text']};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1440px;
        }}
        h1, h2, h3, h4 {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            color: {p['navy']} !important;
            letter-spacing: -0.025em !important;
        }}

        /* Hide Streamlit's auto-generated multipage sidebar nav (prevents duplicate/blank pages) */
        [data-testid="stSidebarNav"],
        [data-testid="stSidebarNavItems"],
        [data-testid="stSidebarNavSeparator"] {{
            display: none !important;
        }}

        /* Premium Dark Sidebar (#0F172A) — high-contrast controls, zero wildcard color leaks */
        [data-testid="stSidebar"] {{
            background-color: {p['sidebar']} !important;
            border-right: 1px solid #1E293B;
        }}
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] label p,
        [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
        [data-testid="stSidebar"] .stMarkdown p,
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{
            color: #E2E8F0 !important;
        }}
        [data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg {{
            color: #94A3B8 !important;
            fill: #94A3B8 !important;
        }}

        /* Toggle text */
        [data-testid="stSidebar"] [data-testid="stToggle"] p {{
            color: #F1F5F9 !important;
            font-size: 0.84rem !important;
            font-weight: 500 !important;
        }}

        /* Date Range Input — crisp dark field with bright white text */
        [data-testid="stSidebar"] [data-testid="stDateInput"] [data-baseweb="input"],
        [data-testid="stSidebar"] [data-testid="stDateInput"] [data-baseweb="base-input"] {{
            background-color: #1E293B !important;
            border-color: #475569 !important;
            border-radius: 8px !important;
        }}
        [data-testid="stSidebar"] [data-testid="stDateInput"] input {{
            background-color: transparent !important;
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
            font-weight: 600 !important;
            font-size: 0.84rem !important;
            caret-color: #FFFFFF !important;
        }}
        [data-testid="stSidebar"] [data-testid="stDateInput"] svg {{
            color: #CBD5E1 !important;
            fill: #CBD5E1 !important;
        }}

        /* Multiselect Containers — dark slate, transparent inner input, fully unclipped wrapping */
        [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"],
        [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div {{
            background-color: #1E293B !important;
            border-color: #475569 !important;
            border-radius: 8px !important;
            min-height: 36px !important;
            height: auto !important;
            max-height: none !important;
            overflow: visible !important;
        }}
        [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div > div,
        [data-testid="stSidebar"] [data-testid="stMultiSelect"] [data-baseweb="select"] > div > div > div {{
            background-color: transparent !important;
            color: #FFFFFF !important;
            max-height: none !important;
            height: auto !important;
            overflow: visible !important;
            flex-wrap: wrap !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="select"] input {{
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="select"] svg {{
            color: #CBD5E1 !important;
            fill: #CBD5E1 !important;
        }}

        /* Selected Filter Chips (Tags) — compact high-contrast royal blue pills */
        [data-testid="stSidebar"] [data-baseweb="tag"] {{
            background-color: {p['primary']} !important;
            border: 1px solid #3B82F6 !important;
            border-radius: 6px !important;
            padding: 1px 6px !important;
            margin: 2px !important;
            height: auto !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="tag"] span,
        [data-testid="stSidebar"] [data-baseweb="tag"] * {{
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
            font-size: 0.72rem !important;
            font-weight: 600 !important;
            line-height: 1.3 !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="tag"] svg {{
            color: #DBEAFE !important;
            fill: #DBEAFE !important;
        }}
        [data-testid="stSidebar"] [data-baseweb="tag"] svg:hover {{
            color: #FFFFFF !important;
            fill: #FFFFFF !important;
        }}

        /* Keep dropdown popovers & calendars crisp dark text on white */
        [data-baseweb="popover"] {{
            color: #111827 !important;
        }}
        [data-baseweb="popover"] li {{
            color: #111827 !important;
        }}

        [data-testid="stSidebar"] hr {{
            border-color: #1E293B !important;
            margin: 0.9rem 0 !important;
        }}

        /* Sidebar Navigation Pills */
        [data-testid="stSidebar"] [data-testid="stRadio"] > div {{
            gap: 4px;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label {{
            width: 100%;
            padding: 8px 12px !important;
            border-radius: 8px !important;
            transition: background-color 0.15s ease, color 0.15s ease;
            border: 1px solid transparent;
            cursor: pointer;
            margin: 0 !important;
            color: #CBD5E1 !important;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
            background-color: {p['sidebar_hover']};
            color: #FFFFFF !important;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
            background-color: rgba(37, 99, 235, 0.25);
            border-color: rgba(59, 130, 246, 0.55);
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {{
            display: none !important;
        }}

        /* Sidebar Reset Button */
        [data-testid="stSidebar"] .stButton > button {{
            background-color: #1E293B !important;
            color: #FFFFFF !important;
            border: 1px solid #475569 !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-size: 0.84rem !important;
            width: 100% !important;
        }}
        [data-testid="stSidebar"] .stButton > button:hover {{
            background-color: {p['primary']} !important;
            border-color: {p['primary']} !important;
            color: #FFFFFF !important;
        }}

        /* Sidebar Brand Block */
        .sb-brand {{
            padding: 6px 4px 10px 4px;
            border-bottom: 1px solid #1E293B;
            margin-bottom: 12px;
        }}
        .sb-brand-row {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .sb-logo {{
            width: 34px;
            height: 34px;
            border-radius: 9px;
            background: {p['primary']};
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.05rem;
            font-weight: 800;
            color: #FFFFFF !important;
            box-shadow: 0 2px 6px rgba(37, 99, 235, 0.35);
        }}
        .sb-title {{
            font-size: 0.96rem;
            font-weight: 800;
            letter-spacing: 0.04em;
            color: #FFFFFF !important;
            line-height: 1.1;
        }}
        .sb-sub {{
            font-size: 0.72rem;
            color: #94A3B8 !important;
            font-weight: 500;
            margin-top: 2px;
        }}
        .sb-meta {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 8px;
            font-size: 0.68rem;
            color: #94A3B8 !important;
        }}
        .sb-pill {{
            background: rgba(124, 58, 237, 0.25);
            color: #DDD6FE !important;
            border: 1px solid rgba(167, 139, 250, 0.3);
            border-radius: 999px;
            padding: 1px 7px;
            font-size: 0.65rem;
            font-weight: 600;
        }}
        .sb-section-label {{
            font-size: 0.66rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #64748B !important;
            margin: 10px 0 4px 4px;
        }}

        /* Page Header */
        .page-hdr {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: flex-start;
            gap: 12px;
            margin-bottom: 18px;
            padding-bottom: 14px;
            border-bottom: 1px solid {p['border']};
        }}
        .page-hdr-title {{
            font-size: 1.7rem;
            font-weight: 800;
            color: {p['navy']};
            letter-spacing: -0.03em;
            margin: 0;
            line-height: 1.15;
        }}
        .page-hdr-sub {{
            font-size: 0.9rem;
            color: {p['muted']};
            margin: 4px 0 0 0;
        }}
        .period-badge {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 999px;
            padding: 5px 12px;
            font-size: 0.74rem;
            font-weight: 600;
            color: {p['text']};
            white-space: nowrap;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }}

        /* SaaS KPI Card */
        .z-kpi {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 15px 16px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
            margin-bottom: 12px;
            height: 100%;
        }}
        .z-kpi:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.07);
            border-color: {p['border_strong']};
        }}
        .z-kpi-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 8px;
        }}
        .z-kpi-title {{
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {p['muted']};
        }}
        .z-kpi-icon {{
            width: 28px;
            height: 28px;
            border-radius: 7px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.9rem;
            background: {p['primary_soft']};
            color: {p['primary']};
        }}
        .z-kpi-icon.pos {{ background: {p['positive_soft']}; color: {p['positive']}; }}
        .z-kpi-icon.neg {{ background: {p['negative_soft']}; color: {p['negative']}; }}
        .z-kpi-icon.warn {{ background: {p['warning_soft']}; color: {p['warning']}; }}
        .z-kpi-icon.sec {{ background: {p['secondary_soft']}; color: {p['secondary']}; }}
        .z-kpi-val {{
            font-size: 1.48rem;
            font-weight: 800;
            color: {p['navy']};
            letter-spacing: -0.025em;
            line-height: 1.15;
        }}
        .z-kpi-val.pos {{ color: {p['positive']}; }}
        .z-kpi-val.neg {{ color: {p['negative']}; }}
        .z-kpi-val.warn {{ color: #B45309; }}
        .z-kpi-sub {{
            font-size: 0.75rem;
            color: {p['muted']};
            margin-top: 6px;
            line-height: 1.3;
        }}

        /* City / Group Summary Card */
        .z-card {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            margin-bottom: 12px;
            transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }}
        .z-card:hover {{
            border-color: {p['border_strong']};
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
        }}
        .z-card-hdr {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
            padding-bottom: 8px;
            border-bottom: 1px solid #F1F5F9;
        }}
        .z-card-title {{
            font-size: 1rem;
            font-weight: 700;
            color: {p['navy']};
        }}
        .z-metric-row {{
            display: flex;
            justify-content: space-between;
            font-size: 0.82rem;
            padding: 3px 0;
            color: {p['text']};
        }}
        .z-metric-row span:first-child {{ color: {p['muted']}; }}
        .z-metric-row strong {{ font-weight: 600; }}

        /* Badges */
        .z-badge {{
            display: inline-block;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            text-transform: uppercase;
            border: 1px solid transparent;
        }}
        .z-badge.pos {{ background: {p['positive_soft']}; color: #15803D; border-color: {p['positive_border']}; }}
        .z-badge.neg {{ background: {p['negative_soft']}; color: #B91C1C; border-color: {p['negative_border']}; }}
        .z-badge.warn {{ background: {p['warning_soft']}; color: #B45309; border-color: {p['warning_border']}; }}
        .z-badge.info {{ background: {p['info_soft']}; color: #1D4ED8; border-color: {p['info_border']}; }}
        .z-badge.sec {{ background: {p['secondary_soft']}; color: #6D28D9; border-color: #DDD6FE; }}
        .z-badge.neutral {{ background: #F1F5F9; color: #475569; border-color: {p['border']}; }}

        /* Callout / Insight Panel */
        .z-callout {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-left: 4px solid {p['primary']};
            border-radius: 10px;
            padding: 13px 16px;
            margin: 10px 0 14px 0;
            font-size: 0.87rem;
            line-height: 1.5;
            color: {p['text']};
        }}
        .z-callout.neg {{ border-left-color: {p['negative']}; background: {p['negative_soft']}; }}
        .z-callout.pos {{ border-left-color: {p['positive']}; background: {p['positive_soft']}; }}
        .z-callout.warn {{ border-left-color: {p['warning']}; background: {p['warning_soft']}; }}
        .z-callout.sec {{ border-left-color: {p['secondary']}; background: {p['secondary_soft']}; }}

        /* Insight Card */
        .z-insight {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 10px;
        }}
        .z-insight-hdr {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 5px;
        }}
        .z-insight-cat {{
            font-size: 0.72rem;
            font-weight: 700;
            color: {p['muted']};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .z-insight-body {{
            font-size: 0.83rem;
            color: {p['text']};
            line-height: 1.45;
        }}

        /* Tabs styling */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            border-bottom: 1px solid {p['border']};
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 8px 8px 0 0;
            font-weight: 600;
            font-size: 0.84rem;
            color: {p['muted']};
            padding: 8px 16px;
        }}
        .stTabs [aria-selected="true"] {{
            color: {p['primary']} !important;
        }}

        /* Subtle responsive adjustments */
        @media (max-width: 900px) {{
            .block-container {{ padding: 1rem 0.75rem; }}
            .page-hdr-title {{ font-size: 1.35rem; }}
            .z-kpi-val {{ font-size: 1.25rem; }}
        }}

        /* Chart card framing via stPlotlyChart */
        [data-testid="stPlotlyChart"] {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 6px 8px 2px 8px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            margin-bottom: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
