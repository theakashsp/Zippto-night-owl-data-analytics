"""Novel Feature 2: City x Hour Night Profitability Heatmap & Operational Heatmaps."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from dashboard.theme import PALETTE, style_plotly


def build_night_profitability_heatmap(df: pd.DataFrame) -> go.Figure | None:
    """City x Night Hour (00:00-03:00 IST) contribution margin per order heatmap.

    Red = negative margin, Green = positive margin, diverging midpoint = ₹0.
    Hover tooltip displays Orders, Net Revenue, Total Costs, and CM/Order.
    """
    night = df[df["is_night"]].copy()
    if night.empty:
        return None

    agg = night.groupby(["city", "hour_ist"], as_index=False).agg(
        orders=("orders", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        contribution_margin=("contribution_margin", "sum"),
    )
    agg["total_cost"] = agg["rider_cost"] + agg["packaging_cost"] + agg["night_store_cost"]
    agg["cm_per_order"] = agg["contribution_margin"] / agg["orders"]

    cities = sorted(agg["city"].unique().tolist())
    hours = [0, 1, 2, 3]
    hour_labels = [f"{h:02d}:00–{h+1:02d}:00" for h in hours]

    z_vals, text_vals, custom_vals = [], [], []
    for c in cities:
        z_row, t_row, c_row = [], [], []
        for h in hours:
            sub = agg[(agg["city"] == c) & (agg["hour_ist"] == h)]
            if sub.empty:
                z_row.append(None)
                t_row.append("N/A")
                c_row.append([0, 0, 0, 0])
            else:
                r = sub.iloc[0]
                z_row.append(round(float(r["cm_per_order"]), 2))
                t_row.append(f"₹{r['cm_per_order']:,.2f}<br>({int(r['orders']):,} ord)")
                c_row.append([int(r["orders"]), float(r["net_revenue"]), float(r["total_cost"]), float(r["contribution_margin"])])
        z_vals.append(z_row)
        text_vals.append(t_row)
        custom_vals.append(c_row)

    # Diverging colorscale anchored symmetrically around 0 (red < 0, white = 0, green > 0)
    flat_vals = [v for row in z_vals for v in row if v is not None]
    abs_max = max(abs(min(flat_vals)), abs(max(flat_vals)), 10.0) if flat_vals else 60.0

    fig = go.Figure(
        data=go.Heatmap(
            z=z_vals,
            x=hour_labels,
            y=cities,
            text=text_vals,
            texttemplate="%{text}",
            textfont=dict(size=11, color=PALETTE["navy"]),
            customdata=custom_vals,
            colorscale=[
                [0.0, "#FCA5A5"],
                [0.42, "#FEE2E2"],
                [0.5, "#FFFFFF"],
                [0.58, "#DCFCE7"],
                [1.0, "#86EFAC"],
            ],
            zmid=0,
            zmin=-abs_max,
            zmax=abs_max,
            colorbar=dict(title="CM/Ord (₹)", thickness=12),
            hovertemplate=(
                "<b>%{y} • %{x} IST</b><br>"
                "CM / Order: ₹%{z:,.2f}<br>"
                "Orders: %{customdata[0]:,}<br>"
                "Net Revenue: ₹%{customdata[1]:,.0f}<br>"
                "Total Cost: ₹%{customdata[2]:,.0f}<br>"
                "Total CM: ₹%{customdata[3]:,.0f}<extra></extra>"
            ),
            xgap=3,
            ygap=3,
        )
    )
    fig = style_plotly(fig, "Night Profitability Heatmap — City × Hour (CM / Order, ₹)", height=320)
    fig.update_layout(hovermode="closest")
    return fig


def build_hourly_order_heatmap(df: pd.DataFrame) -> go.Figure | None:
    """Day-of-week x Hour IST order volume heatmap."""
    if df.empty:
        return None
    work = df.copy()
    work["dow"] = pd.to_datetime(work["order_date_ist"]).dt.day_name()
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    agg = work.groupby(["dow", "hour_ist"], as_index=False)["orders"].sum()
    piv = agg.pivot(index="dow", columns="hour_ist", values="orders").reindex(dow_order).fillna(0)
    x_labels = [f"{h:02d}:00" for h in piv.columns]

    fig = go.Figure(
        data=go.Heatmap(
            z=piv.values,
            x=x_labels,
            y=piv.index.tolist(),
            colorscale=[[0.0, "#EFF6FF"], [0.5, "#60A5FA"], [1.0, "#1D4ED8"]],
            colorbar=dict(title="Orders", thickness=12),
            hovertemplate="<b>%{y} • %{x} IST</b><br>Orders: %{z:,.0f}<extra></extra>",
            xgap=2,
            ygap=2,
        )
    )
    fig = style_plotly(fig, "Order Density Heatmap — Day of Week × Hour (IST)", height=300)
    fig.update_layout(hovermode="closest")
    return fig


def build_city_metric_heatmap(df: pd.DataFrame) -> go.Figure | None:
    """Normalized City performance heatmap across key KPIs (shows raw values as text)."""
    if df.empty:
        return None
    city = df.groupby("city", as_index=False).agg(
        orders=("orders", "sum"),
        net_gmv=("net_gmv", "sum"),
        on_time_orders=("on_time_orders", "sum"),
        gross_gmv=("gross_gmv", "sum"),
        refunded_gmv=("refunded_gmv", "sum"),
        cm=("contribution_margin", "sum"),
    )
    city["aov"] = city["gross_gmv"] / city["orders"]
    city["on_time_pct"] = 100.0 * city["on_time_orders"] / city["orders"]
    city["refund_pct"] = 100.0 * city["refunded_gmv"] / city["gross_gmv"]
    city["cm_per_ord"] = city["cm"] / city["orders"]

    # Metric specs: (col, label, higher_is_better, fmt)
    specs = [
        ("net_gmv", "Net GMV (₹)", True, lambda v: f"₹{v/1e7:.2f}Cr" if v >= 1e7 else f"₹{v/1e5:.1f}L"),
        ("orders", "Orders", True, lambda v: f"{v:,.0f}"),
        ("aov", "AOV (₹)", True, lambda v: f"₹{v:,.0f}"),
        ("on_time_pct", "On-Time %", True, lambda v: f"{v:.1f}%"),
        ("refund_pct", "Refund %", False, lambda v: f"{v:.2f}%"),
        ("cm_per_ord", "CM / Order", True, lambda v: f"₹{v:,.1f}"),
    ]

    z_norm, text_mat = [], []
    for _, row in city.iterrows():
        zr, tr = [], []
        for col, _, higher_better, ffn in specs:
            mn, mx = city[col].min(), city[col].max()
            score = 0.5 if mx == mn else (row[col] - mn) / (mx - mn)
            if not higher_better:
                score = 1.0 - score
            zr.append(round(float(score), 3))
            tr.append(ffn(float(row[col])))
        z_norm.append(zr)
        text_mat.append(tr)

    fig = go.Figure(
        data=go.Heatmap(
            z=z_norm,
            x=[s[1] for s in specs],
            y=city["city"].tolist(),
            text=text_mat,
            texttemplate="%{text}",
            textfont=dict(size=11, color=PALETTE["navy"]),
            colorscale=[[0.0, "#FEE2E2"], [0.5, "#FEF9C3"], [1.0, "#DCFCE7"]],
            showscale=False,
            hovertemplate="<b>%{y}</b> • %{x}: %{text}<extra></extra>",
            xgap=4,
            ygap=4,
        )
    )
    fig = style_plotly(fig, "City Performance Matrix (Relative Score: Green = Better, Red = Weaker)", height=290)
    fig.update_layout(hovermode="closest")
    return fig
