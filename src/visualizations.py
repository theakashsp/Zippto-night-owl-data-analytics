"""Reusable Plotly chart builders with consistent Zippto Night Owl styling."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.config import COLORS

PLOT_LAYOUT = dict(
    template="plotly_white",
    font=dict(family="Inter, Segoe UI, Arial, sans-serif", color=COLORS["navy"], size=12),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=40, r=24, t=48, b=40),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    hovermode="x unified",
)


def apply_theme(fig: go.Figure, title: str, yaxis_title: str = "", xaxis_title: str = "") -> go.Figure:
    """Apply consistent corporate styling to a Plotly figure."""
    fig.update_layout(
        **PLOT_LAYOUT,
        title=dict(text=title, font=dict(size=15, color=COLORS["navy"]), x=0.01),
        yaxis_title=yaxis_title,
        xaxis_title=xaxis_title,
    )
    fig.update_xaxes(showgrid=False, linecolor=COLORS["border"])
    fig.update_yaxes(gridcolor=COLORS["border"], zerolinecolor=COLORS["slate"])
    return fig


def bar_night_vs_day(df: pd.DataFrame, y_col: str, title: str, yaxis_title: str, fmt: str = ",.1f") -> go.Figure:
    """Bar chart comparing Night vs Day metrics with color-coding."""
    color_map = {"Night": COLORS["red"], "Day": COLORS["blue"]}
    fig = px.bar(
        df,
        x="period",
        y=y_col,
        color="period",
        color_discrete_map=color_map,
        text=df[y_col].map(lambda v: f"{v:{fmt}}"),
    )
    fig.update_traces(textposition="outside", showlegend=False)
    fig.update_layout(hovermode="x")
    return apply_theme(fig, title, yaxis_title=yaxis_title, xaxis_title="")


def hourly_cm_chart(df: pd.DataFrame) -> go.Figure:
    """Bar chart of contribution margin per order by IST hour (green >= 0, red < 0)."""
    colors = [COLORS["green"] if v >= 0 else COLORS["red"] for v in df["cm_per_order"]]
    fig = go.Figure(
        data=[
            go.Bar(
                x=df["hour_ist"].astype(str).str.zfill(2) + ":00",
                y=df["cm_per_order"],
                marker_color=colors,
                text=df["cm_per_order"].map(lambda v: f"₹{v:,.1f}"),
                textposition="outside",
                hovertemplate="<b>Hour %{x} IST</b><br>CM/Order: ₹%{y:,.2f}<extra></extra>",
            )
        ]
    )
    fig.add_hline(y=0, line_dash="dash", line_color=COLORS["navy"], line_width=1)
    return apply_theme(fig, "Contribution Margin per Order by Hour (IST)", yaxis_title="CM / Order (₹)", xaxis_title="Hour of Day (IST)")


def city_cm_chart(df: pd.DataFrame, value_col: str = "cm_per_night_order", title: str = "Night Contribution Margin per Order by City") -> go.Figure:
    """Horizontal bar chart of city profitability (green >= 0, red < 0)."""
    sorted_df = df.sort_values(value_col)
    colors = [COLORS["green"] if v >= 0 else COLORS["red"] for v in sorted_df[value_col]]
    fig = go.Figure(
        data=[
            go.Bar(
                y=sorted_df["city"],
                x=sorted_df[value_col],
                orientation="h",
                marker_color=colors,
                text=sorted_df[value_col].map(lambda v: f"₹{v:,.2f}"),
                textposition="outside",
            )
        ]
    )
    fig.add_vline(x=0, line_dash="dash", line_color=COLORS["navy"], line_width=1)
    fig.update_layout(hovermode="y")
    return apply_theme(fig, title, yaxis_title="", xaxis_title="₹ per Order")


def revenue_vs_cost_breakdown(df: pd.DataFrame) -> go.Figure:
    """Stacked comparison of per-order Net Revenue vs Cost components (Night vs Day)."""
    fig = go.Figure()
    periods = df["period"].tolist()
    fig.add_trace(go.Bar(name="Net Revenue", x=periods, y=df["avg_net_revenue"], marker_color=COLORS["green"]))
    fig.add_trace(go.Bar(name="Rider Cost", x=periods, y=-df["avg_rider_cost"], marker_color=COLORS["amber"]))
    fig.add_trace(go.Bar(name="Packaging Cost", x=periods, y=-df["avg_packaging_cost"], marker_color=COLORS["blue_light"]))
    fig.add_trace(go.Bar(name="Night Store Cost", x=periods, y=-df["avg_night_store_cost"], marker_color=COLORS["red"]))
    fig.update_layout(barmode="relative")
    fig.add_hline(y=0, line_color=COLORS["navy"], line_width=1)
    return apply_theme(fig, "Per-Order Revenue vs Cost Breakdown (₹)", yaxis_title="₹ per Order (+ Revenue / − Cost)", xaxis_title="")


def weekly_lift_chart(df: pd.DataFrame) -> go.Figure:
    """Weekly experiment frequency lift (%) across Weeks 9-16."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["week_num"],
            y=df["freq_lift_pct"],
            mode="lines+markers+text",
            name="Frequency Lift (%)",
            line=dict(color=COLORS["blue"], width=3),
            marker=dict(size=9),
            text=df["freq_lift_pct"].map(lambda v: f"{v:+.1f}%"),
            textposition="top center",
        )
    )
    fig.add_hline(y=0, line_dash="dash", line_color=COLORS["slate"], line_width=1)
    return apply_theme(fig, "Weekly Free-Delivery Lift in Night Orders / Assigned User", yaxis_title="Lift (%)", xaxis_title="Week Number")
