"""Page 4: Experiment Analysis — 'Free Delivery Experiment'."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import badge_html, callout, fmt_inr_exact, page_header
from dashboard.theme import PALETTE, style_plotly


def _sig_badge(p_value: float) -> tuple[str, str]:
    """Classify statistical significance honestly (alpha = 0.05)."""
    if p_value < 0.05:
        return "Statistically Significant", "pos"
    if p_value < 0.15:
        return "Insufficient Evidence", "warn"
    return "Not Statistically Significant", "neutral"


def render(
    exp_city: pd.DataFrame,
    exp_weekly_city: pd.DataFrame,
    exp_balance: pd.DataFrame,
    exp_metrics: pd.DataFrame,
    summary: dict,
    filter_state: dict,
) -> None:
    cities_txt = "All 4 cities" if len(filter_state["cities"]) == 4 else ", ".join(filter_state["cities"])
    page_header(
        "Free Delivery Experiment",
        "Customer-level randomized test: ₹0 night fee (treatment) vs ₹25 night fee (control) across 42,000 assigned users.",
        badge_text=f"🧪 Weeks 9–16 • {cities_txt}",
    )

    sel_cities = filter_state["cities"]
    sel_groups = filter_state["exp_groups"]
    wk_lo, wk_hi = filter_state["week_range"]

    ec = exp_city[exp_city["city"].isin(sel_cities) & exp_city["experiment_group"].isin(sel_groups)]
    ew = exp_weekly_city[
        exp_weekly_city["city"].isin(sel_cities)
        & exp_weekly_city["experiment_group"].isin(sel_groups)
        & exp_weekly_city["week_num"].between(max(wk_lo, 9), max(wk_hi, 9))
    ]
    if ec.empty:
        st.warning("No experiment records match the selected City / Group filters.")
        return

    grp = ec.groupby("experiment_group", as_index=False).agg(
        assigned_users=("assigned_users", "sum"),
        converted_users=("converted_users", "sum"),
        night_orders=("night_orders", "sum"),
        night_gmv=("night_gmv", "sum"),
        night_cm=("night_cm", "sum"),
    )
    grp["conv_pct"] = 100.0 * grp["converted_users"] / grp["assigned_users"]
    grp["orders_per_user"] = grp["night_orders"] / grp["assigned_users"]
    grp["aov"] = grp["night_gmv"] / grp["night_orders"].replace(0, pd.NA)
    grp["cm_per_order"] = grp["night_cm"] / grp["night_orders"].replace(0, pd.NA)

    # Treatment vs Control side-by-side summary cards
    tc_cols = st.columns(2)
    for idx, g_name in enumerate(["free_delivery", "control"]):
        sub = grp[grp["experiment_group"] == g_name]
        with tc_cols[idx]:
            if sub.empty:
                st.info(f"`{g_name}` is excluded by current sidebar filter.")
                continue
            r = sub.iloc[0]
            label = "Treatment: Free Delivery (₹0 fee)" if g_name == "free_delivery" else "Control: Standard Night Fee (₹25)"
            b_tone = "sec" if g_name == "free_delivery" else "neutral"
            st.markdown(
                f"""
                <div class="z-card">
                    <div class="z-card-hdr">
                        <span class="z-card-title">{label}</span>
                        <span class="z-badge {b_tone}">{int(r['assigned_users']):,} users</span>
                    </div>
                    <div class="z-metric-row"><span>Converted Night Users</span><strong>{int(r['converted_users']):,} ({r['conv_pct']:.2f}%)</strong></div>
                    <div class="z-metric-row"><span>Night Orders / Assigned User</span><strong>{r['orders_per_user']:.4f}</strong></div>
                    <div class="z-metric-row"><span>Total Night Orders</span><strong>{int(r['night_orders']):,}</strong></div>
                    <div class="z-metric-row"><span>Night AOV</span><strong>{f"₹{r['aov']:,.2f}" if pd.notna(r['aov']) else 'N/A'}</strong></div>
                    <div class="z-metric-row"><span>Night CM / Order</span><strong style="color:{PALETTE['negative'] if (pd.notna(r['cm_per_order']) and r['cm_per_order'] < 0) else PALETTE['positive']}">{fmt_inr_exact(r['cm_per_order']) if pd.notna(r['cm_per_order']) else 'N/A'}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Significance status badges (full 42,000 cohort — NEVER claim non-significant result as proven!)
    st.markdown("#### Statistical Hypothesis Results & Significance Status (Full Cohort, n = 42,000)")
    badge_cols = st.columns(3)
    for idx, (_, m) in enumerate(exp_metrics.iterrows()):
        sig_label, sig_tone = _sig_badge(float(m["p_value"]))
        p_txt = "< 0.0001" if float(m["p_value"]) < 0.0001 else f"{float(m['p_value']):.4f}"
        with badge_cols[idx % 3]:
            st.markdown(
                f"""
                <div class="z-insight">
                    <div class="z-insight-hdr">
                        <span class="z-insight-cat">{m['metric']}</span>
                        {badge_html(sig_label, sig_tone)}
                    </div>
                    <div class="z-insight-body">
                        <strong>Lift: {m['rel_lift_pct']:+.2f}%</strong> (Δ = {m['abs_diff']:+.3f})<br/>
                        <span style="color:{PALETTE['muted']};font-size:0.75rem;">
                            95% CI: [{m['ci_low']:+.3f}, {m['ci_high']:+.3f}] • <em>p</em> = {p_txt} • {m['method']}
                        </span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Confidence interval visualization (normalized relative lift %)
    ci_rows = []
    for _, m in exp_metrics.iterrows():
        ctrl_v = float(m["control"])
        if abs(ctrl_v) > 1e-6:
            ci_rows.append({
                "metric": m["metric"],
                "lift_pct": float(m["rel_lift_pct"]),
                "ci_lo_pct": 100.0 * float(m["ci_low"]) / abs(ctrl_v),
                "ci_hi_pct": 100.0 * float(m["ci_high"]) / abs(ctrl_v),
                "sig": "Significant (p < 0.05)" if float(m["p_value"]) < 0.05 else "Not Significant (p ≥ 0.05)",
            })
    ci_df = pd.DataFrame(ci_rows)

    c1, c2 = st.columns([1.2, 1.0])
    with c1:
        # Compare Treatment vs Control normalized bars for Conversion & Orders/User
        cmp_long = grp.melt(
            id_vars="experiment_group",
            value_vars=["conv_pct", "orders_per_user"],
            var_name="metric",
            value_name="value",
        )
        cmp_long["metric"] = cmp_long["metric"].map({"conv_pct": "Conversion (%)", "orders_per_user": "Orders / Assigned User"})
        fig_bar = px.bar(
            cmp_long, x="metric", y="value", color="experiment_group", barmode="group",
            facet_col="metric", facet_col_spacing=0.1,
            color_discrete_map={"free_delivery": PALETTE["secondary"], "control": PALETTE["muted"]},
        )
        fig_bar.update_yaxes(matches=None)
        fig_bar.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        st.plotly_chart(style_plotly(fig_bar, "Treatment vs Control Comparison", "", "", height=300), width="stretch")

    with c2:
        if not ci_df.empty:
            fig_ci = go.Figure()
            for _, r in ci_df.iterrows():
                color = PALETTE["primary"] if "Significant (" in r["sig"] else PALETTE["muted"]
                fig_ci.add_trace(
                    go.Scatter(
                        x=[r["ci_lo_pct"], r["ci_hi_pct"]],
                        y=[r["metric"], r["metric"]],
                        mode="lines",
                        line=dict(color=color, width=3),
                        showlegend=False,
                        hoverinfo="skip",
                    )
                )
                fig_ci.add_trace(
                    go.Scatter(
                        x=[r["lift_pct"]],
                        y=[r["metric"]],
                        mode="markers",
                        marker=dict(size=10, color=color),
                        showlegend=False,
                        hovertemplate=f"<b>{r['metric']}</b><br>Rel Diff: {r['lift_pct']:+.2f}%<br>95% CI: [{r['ci_lo_pct']:+.1f}%, {r['ci_hi_pct']:+.1f}%]<extra></extra>",
                    )
                )
            fig_ci.add_vline(x=0, line_dash="dash", line_color=PALETTE["navy"], line_width=1)
            st.plotly_chart(style_plotly(fig_ci, "95% Confidence Intervals (Relative Diff % vs |Control|)", "", "Relative Diff (%)", height=300), width="stretch")

    # Weekly Novelty Effect
    st.markdown("#### Weekly Novelty Effect (Weeks 9–16)")
    if not ew.empty and {"free_delivery", "control"}.issubset(set(ew["experiment_group"].unique())):
        wk = ew.groupby(["week_num", "experiment_group"], as_index=False).agg(
            assigned_users=("assigned_users", "sum"),
            night_orders=("night_orders", "sum"),
        )
        wk["orders_per_user"] = wk["night_orders"] / wk["assigned_users"]
        piv = wk.pivot(index="week_num", columns="experiment_group", values="orders_per_user").reset_index()
        piv["freq_lift_pct"] = 100.0 * (piv["free_delivery"] - piv["control"]) / piv["control"]

        w1, w2 = st.columns(2)
        with w1:
            fig_wf = px.line(
                wk, x="week_num", y="orders_per_user", color="experiment_group", markers=True,
                color_discrete_map={"free_delivery": PALETTE["secondary"], "control": PALETTE["muted"]},
            )
            st.plotly_chart(style_plotly(fig_wf, "Weekly Night Orders per Assigned User", "Orders / User", "Week Number", height=290), width="stretch")
        with w2:
            fig_lift = go.Figure(
                go.Scatter(
                    x=piv["week_num"], y=piv["freq_lift_pct"], mode="lines+markers+text",
                    text=piv["freq_lift_pct"].map(lambda v: f"{v:+.1f}%"), textposition="top center",
                    line=dict(color=PALETTE["primary"], width=3), marker=dict(size=8), name="Lift %",
                )
            )
            fig_lift.add_hline(y=0, line_dash="dash", line_color=PALETTE["negative"], line_width=1.2)
            st.plotly_chart(style_plotly(fig_lift, "Weekly Frequency Lift (%) — Novelty Decay", "Lift (%)", "Week Number", height=290), width="stretch")

        tr = summary.get("experiment", {}).get("novelty_trend", {})
        freq_m = exp_metrics[exp_metrics["metric"].str.contains("Orders / Assigned")].iloc[0]
        conv_m = exp_metrics[exp_metrics["metric"].str.contains("Conversion Rate")].iloc[0]
        cm_m = exp_metrics[exp_metrics["metric"].str.contains("CM / Order")].iloc[0]
        first_wk = piv.iloc[0]
        last_wk = piv.iloc[-1]
        conv_sig_txt = "statistically significant" if float(conv_m["p_value"]) < 0.05 else "not statistically significant"
        callout(
            f"<strong>Experiment Interpretation (Full Cohort + Filtered Trend):</strong> "
            f"Full-cohort pooled frequency lift (<strong>{float(freq_m['rel_lift_pct']):+.2f}%</strong>) is <strong>statistically significant</strong>, "
            f"while the displayed weekly lift moved from <strong>{float(first_wk['freq_lift_pct']):+.2f}% (Wk {int(first_wk['week_num'])})</strong> "
            f"to <strong>{float(last_wk['freq_lift_pct']):+.2f}% (Wk {int(last_wk['week_num'])})</strong> "
            f"(full-cohort linear slope = <strong>{tr.get('slope_pct_pts_per_week', 0):+.2f} pp/week</strong>, R² = {tr.get('r_squared', 0):.3f}, <em>p</em> = {tr.get('p_value', 1):.4f}). "
            f"Overall conversion lift ({float(conv_m['abs_diff']):+.2f} pp, <em>p</em> = {float(conv_m['p_value']):.3f}) is <strong>{conv_sig_txt}</strong>, "
            f"and waiving the ₹25 fee changed night CM/order by <strong>{fmt_inr_exact(float(cm_m['abs_diff']))}/order</strong>.",
            tone="warn",
        )

    with st.expander("Randomization & Sample Ratio Mismatch (SRM) Balance Checks"):
        st.dataframe(exp_balance, width="stretch", hide_index=True)
