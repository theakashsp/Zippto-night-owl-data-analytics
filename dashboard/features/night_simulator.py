"""Novel Feature 1: Interactive CFO Night Operations Simulator.

Clearly separated from historical actuals — explores hypothetical 'what-if'
pricing, basket size, volume, and cost levers over a standard 56-night (8-week) window.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import callout, fmt_inr, fmt_inr_exact, kpi_card
from dashboard.theme import PALETTE, style_plotly


def render_night_simulator(summary: dict) -> None:
    st.markdown("### Night Operations Simulator")
    callout(
        "<strong>Hypothetical Scenario Simulation:</strong> This tool models <em>what-if</em> unit economics over an "
        "<strong>8-week (56-night)</strong> window using Zippto's cost-sheet formula: "
        "<code>Net Revenue = 22% × (GMV × (1 − refund%) − discount) + delivery fee</code>. "
        "Actual historical results are never modified.",
        tone="sec",
    )

    # Pull actual baseline defaults from summary_metrics.json
    night_pnl = next(
        (r for r in summary.get("unit_economics", {}).get("night_day_pnl", []) if r.get("period") == "Night"),
        {},
    )
    base_orders = int(night_pnl.get("orders", 29343))
    base_gmv = float(night_pnl.get("gross_gmv", 13940154.26))
    base_ref = float(night_pnl.get("refunded_gmv", 378998.28))
    base_disc = float(night_pnl.get("total_discount", 318078.94))
    base_fee_total = float(night_pnl.get("total_delivery_fee", 339725.0))
    base_store_total = float(night_pnl.get("total_night_store_cost", 2060800.0))

    base_aov = base_gmv / base_orders if base_orders else 475.08
    base_ref_pct = base_ref / base_gmv if base_gmv else 0.0272
    base_disc_ord = base_disc / base_orders if base_orders else 10.84
    base_fee = base_fee_total / base_orders if base_orders else 11.58
    base_rider = float(night_pnl.get("total_rider_cost", 1701894.0)) / base_orders if base_orders else 58.0
    base_pkg = float(night_pnl.get("total_packaging_cost", 205401.0)) / base_orders if base_orders else 7.0
    base_stores = 16
    nights = 56
    base_cost_per_store_night = base_store_total / (base_stores * nights)

    # Compute current baseline exact economics
    def _calc(fee: float, aov: float, orders: float, rider: float, pkg: float, store_cost_night: float, active_stores: int, mov_applied: bool, mov_val: float) -> dict:
        # Transparent illustrative MOV effect: if MOV > AOV, model modest lift capped carefully
        eff_aov = max(aov, mov_val * 0.96) if (mov_applied and mov_val > aov) else aov
        eff_net_rev = 0.22 * (eff_aov * (1.0 - base_ref_pct) - base_disc_ord) + fee
        var_cm = eff_net_rev - rider - pkg
        fixed_total = store_cost_night * active_stores * nights
        total_rev = eff_net_rev * orders
        total_var_cost = (rider + pkg) * orders
        total_cost = total_var_cost + fixed_total
        total_cm = total_rev - total_cost
        cm_per_order = total_cm / orders if orders > 0 else 0.0
        be_orders = (fixed_total / var_cm) if var_cm > 0 else None
        req_fee = (fixed_total / orders + rider + pkg - 0.22 * (eff_aov * (1.0 - base_ref_pct) - base_disc_ord)) if orders > 0 else None
        return {
            "eff_aov": eff_aov,
            "net_rev_ord": eff_net_rev,
            "var_cm": var_cm,
            "total_rev": total_rev,
            "total_cost": total_cost,
            "fixed_total": fixed_total,
            "total_cm": total_cm,
            "cm_per_order": cm_per_order,
            "be_orders": be_orders,
            "be_orders_per_store_night": (be_orders / (active_stores * nights)) if (be_orders is not None and active_stores > 0) else None,
            "req_fee": req_fee,
        }

    base_res = _calc(base_fee, base_aov, base_orders, base_rider, base_pkg, base_cost_per_store_night, base_stores, False, 0.0)

    c_inp, c_out = st.columns([1.05, 1.45])
    with c_inp:
        st.markdown("#### Adjust Scenario Assumptions")
        sim_fee = st.slider("Night Delivery Fee (₹/order)", 0.0, 50.0, 25.0, step=1.0, key="sim_fee")
        sim_mov = st.slider("Minimum Order Value (MOV, ₹)", 0, 1000, 0, step=50, key="sim_mov", help="Optional MOV floor; illustrates effect if set above AOV.")
        sim_aov = st.slider("Average Basket Size (AOV, ₹)", 300.0, 900.0, float(round(base_aov, 0)), step=10.0, key="sim_aov")
        sim_orders = st.slider("Expected 8-Week Night Orders", 5000, 60000, int(base_orders), step=500, key="sim_orders")
        sim_rider = st.slider("Rider Cost (₹/order)", 30.0, 80.0, float(round(base_rider, 0)), step=1.0, key="sim_rider")
        sim_pkg = st.slider("Packaging Cost (₹/order)", 3.0, 15.0, float(round(base_pkg, 0)), step=0.5, key="sim_pkg")
        sim_store_cost = st.slider("Store Cost (₹/store-night)", 1000.0, 4000.0, float(round(base_cost_per_store_night, 0)), step=100.0, key="sim_sc")
        sim_stores = st.slider("Active Night-Enabled Stores", 4, 24, base_stores, step=2, key="sim_stores")

    prop_res = _calc(
        sim_fee, sim_aov, sim_orders, sim_rider, sim_pkg, sim_store_cost, sim_stores,
        mov_applied=(sim_mov > 0), mov_val=float(sim_mov),
    )

    with c_out:
        st.markdown("#### Current Actual vs Proposed Scenario (8 Weeks)")
        col_cur, col_prop = st.columns(2)
        with col_cur:
            st.markdown(
                f"""
                <div class="z-card">
                    <div class="z-card-hdr">
                        <span class="z-card-title">Current Baseline</span>
                        <span class="z-badge neutral">Actual</span>
                    </div>
                    <div class="z-metric-row"><span>Night Orders (56 nights)</span><strong>{base_orders:,}</strong></div>
                    <div class="z-metric-row"><span>Estimated Net Revenue</span><strong>{fmt_inr(base_res['total_rev'])}</strong></div>
                    <div class="z-metric-row"><span>Estimated Total Cost</span><strong>{fmt_inr(base_res['total_cost'])}</strong></div>
                    <div class="z-metric-row"><span>CM / Order</span><strong style="color:{PALETTE['negative']}">{fmt_inr_exact(base_res['cm_per_order'])}</strong></div>
                    <div class="z-metric-row"><span>Total Contribution</span><strong style="color:{PALETTE['negative']}">{fmt_inr(base_res['total_cm'])}</strong></div>
                    <div class="z-metric-row"><span>Avg Delivery Fee</span><strong>₹{base_fee:,.2f}</strong></div>
                    <div class="z-metric-row"><span>Break-Even Volume</span><strong>{f"{base_res['be_orders']:,.0f}" if base_res['be_orders'] else 'N/A'}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_prop:
            p_color = PALETTE["positive"] if prop_res["total_cm"] >= 0 else PALETTE["negative"]
            p_badge = ('pos', 'Profitable') if prop_res["total_cm"] >= 0 else ('neg', 'Loss-Making')
            st.markdown(
                f"""
                <div class="z-card">
                    <div class="z-card-hdr">
                        <span class="z-card-title">Proposed Scenario</span>
                        <span class="z-badge {p_badge[0]}">{p_badge[1]}</span>
                    </div>
                    <div class="z-metric-row"><span>Night Orders (56 nights)</span><strong>{sim_orders:,}</strong></div>
                    <div class="z-metric-row"><span>Estimated Net Revenue</span><strong>{fmt_inr(prop_res['total_rev'])}</strong></div>
                    <div class="z-metric-row"><span>Estimated Total Cost</span><strong>{fmt_inr(prop_res['total_cost'])}</strong></div>
                    <div class="z-metric-row"><span>CM / Order</span><strong style="color:{p_color}">{fmt_inr_exact(prop_res['cm_per_order'])}</strong></div>
                    <div class="z-metric-row"><span>Total Contribution</span><strong style="color:{p_color}">{fmt_inr(prop_res['total_cm'])}</strong></div>
                    <div class="z-metric-row"><span>Delta vs Current</span><strong style="color:{PALETTE['positive'] if prop_res['total_cm'] >= base_res['total_cm'] else PALETTE['negative']}">{fmt_inr(prop_res['total_cm'] - base_res['total_cm'])}</strong></div>
                    <div class="z-metric-row"><span>Break-Even Volume</span><strong>{f"{prop_res['be_orders']:,.0f}" if prop_res['be_orders'] else 'Unreachable (Var CM ≤ 0)'}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        k1, k2, k3 = st.columns(3)
        with k1:
            req_fee_txt = f"₹{max(prop_res['req_fee'], 0.0):,.2f}" if prop_res["req_fee"] is not None else "N/A"
            kpi_card("Break-Even Fee", req_fee_txt, "Min fee at selected volume", "sec", "⚖️")
        with k2:
            be_sn = f"{prop_res['be_orders_per_store_night']:.1f}" if prop_res["be_orders_per_store_night"] else "N/A"
            kpi_card("BE Orders / Store-Night", be_sn, f"Across {sim_stores} active stores", "info", "🏪")
        with k3:
            delta_ord = prop_res["cm_per_order"] - base_res["cm_per_order"]
            kpi_card("CM/Order Improvement", fmt_inr_exact(delta_ord), f"vs {fmt_inr_exact(base_res['cm_per_order'])} baseline", "pos" if delta_ord >= 0 else "neg", "📈")

        # Profitability curve across order volumes
        vols = np.linspace(5000, 60000, 56)
        cm_curve_prop = prop_res["var_cm"] * vols - prop_res["fixed_total"]
        cm_curve_base = base_res["var_cm"] * vols - base_res["fixed_total"]

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=vols, y=cm_curve_base, mode="lines", name="Current Baseline",
                line=dict(color=PALETTE["muted"], width=2, dash="dash"),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=vols, y=cm_curve_prop, mode="lines", name="Proposed Scenario",
                line=dict(color=PALETTE["primary"], width=3),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=[sim_orders], y=[prop_res["total_cm"]], mode="markers", name="Selected Volume",
                marker=dict(size=11, color=PALETTE["positive"] if prop_res["total_cm"] >= 0 else PALETTE["negative"], line=dict(color="#FFFFFF", width=2)),
            )
        )
        fig.add_hline(y=0, line_dash="dot", line_color=PALETTE["navy"], line_width=1.2)
        if prop_res["be_orders"] is not None and 5000 <= prop_res["be_orders"] <= 60000:
            fig.add_vline(x=prop_res["be_orders"], line_dash="dot", line_color=PALETTE["positive"], annotation_text=f"BE: {prop_res['be_orders']:,.0f}")
        st.plotly_chart(
            style_plotly(fig, "Simulated 8-Week Total Contribution vs Order Volume", "Total CM (₹)", "8-Week Night Orders", height=320),
            width="stretch",
        )
