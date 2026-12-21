"""Customer-level A/B experiment analysis for the Zippto Night Owl free-delivery test.

All statistical tests respect the customer as the randomization unit:
  - SRM check (chi-square goodness-of-fit against 50/50 split)
  - Randomization balance checks (city chi-square, tenure & pre-launch orders t-test)
  - Conversion rate: two-proportion z-test + analytical/bootstrap 95% CI
  - Order frequency (orders per assigned user): Welch t-test + customer-level bootstrap 95% CI
  - Night AOV & CM per order: cluster/customer-level bootstrap 95% CI
  - Weekly novelty analysis across Weeks 9-16
"""

from __future__ import annotations

from typing import Any, Dict

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from src.config import BOOTSTRAP_ITERATIONS, CONTROL_GROUP, RANDOM_SEED, TREATMENT_GROUP


def two_proportion_z_test(x_treat: int, n_treat: int, x_ctrl: int, n_ctrl: int) -> Dict[str, float]:
    """Two-sided two-proportion z-test with unpooled 95% CI on absolute difference."""
    p_t = x_treat / n_treat
    p_c = x_ctrl / n_ctrl
    p_pool = (x_treat + x_ctrl) / (n_treat + n_ctrl)
    se_pool = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_treat + 1.0 / n_ctrl))
    z_stat = (p_t - p_c) / se_pool if se_pool > 0 else 0.0
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))

    se_diff = np.sqrt(p_t * (1.0 - p_t) / n_treat + p_c * (1.0 - p_c) / n_ctrl)
    diff = p_t - p_c
    ci_low = diff - 1.96 * se_diff
    ci_high = diff + 1.96 * se_diff
    rel_lift = (diff / p_c * 100.0) if p_c > 0 else np.nan
    return {
        "treatment": float(p_t),
        "control": float(p_c),
        "abs_diff": float(diff),
        "rel_lift_pct": float(rel_lift),
        "z_stat": float(z_stat),
        "p_value": p_val,
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
    }


def customer_bootstrap_diff(
    treat_vals: np.ndarray,
    ctrl_vals: np.ndarray,
    n_boot: int = BOOTSTRAP_ITERATIONS,
    seed: int = RANDOM_SEED,
) -> Dict[str, float]:
    """Customer-level bootstrap confidence interval for difference in means."""
    rng = np.random.default_rng(seed)
    t_arr = np.asarray(treat_vals, dtype=float)
    c_arr = np.asarray(ctrl_vals, dtype=float)

    t_mean = float(t_arr.mean())
    c_mean = float(c_arr.mean())
    diff = t_mean - c_mean
    rel_lift = (diff / c_mean * 100.0) if c_mean != 0 else np.nan

    t_idx = rng.integers(0, len(t_arr), size=(n_boot, len(t_arr)))
    c_idx = rng.integers(0, len(c_arr), size=(n_boot, len(c_arr)))
    boot_diffs = t_arr[t_idx].mean(axis=1) - c_arr[c_idx].mean(axis=1)
    ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])

    t_stat, p_val = stats.ttest_ind(t_arr, c_arr, equal_var=False)
    return {
        "treatment": t_mean,
        "control": c_mean,
        "abs_diff": float(diff),
        "rel_lift_pct": float(rel_lift),
        "t_stat": float(t_stat),
        "p_value": float(p_val),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
    }


def customer_cluster_ratio_bootstrap(
    treat_num: np.ndarray,
    treat_den: np.ndarray,
    ctrl_num: np.ndarray,
    ctrl_den: np.ndarray,
    n_boot: int = BOOTSTRAP_ITERATIONS,
    seed: int = RANDOM_SEED,
) -> Dict[str, float]:
    """Cluster (customer-level) bootstrap for ratio metrics like AOV and CM per order.

    Resamples customers with replacement (never individual orders) to preserve
    within-customer correlation.
    """
    rng = np.random.default_rng(seed)
    tn, td = np.asarray(treat_num, dtype=float), np.asarray(treat_den, dtype=float)
    cn, cd = np.asarray(ctrl_num, dtype=float), np.asarray(ctrl_den, dtype=float)

    t_ratio = float(tn.sum() / td.sum())
    c_ratio = float(cn.sum() / cd.sum())
    diff = t_ratio - c_ratio
    rel_lift = (diff / c_ratio * 100.0) if c_ratio != 0 else np.nan

    t_idx = rng.integers(0, len(tn), size=(n_boot, len(tn)))
    c_idx = rng.integers(0, len(cn), size=(n_boot, len(cn)))
    boot_t = tn[t_idx].sum(axis=1) / np.maximum(td[t_idx].sum(axis=1), 1e-9)
    boot_c = cn[c_idx].sum(axis=1) / np.maximum(cd[c_idx].sum(axis=1), 1e-9)
    boot_diffs = boot_t - boot_c

    ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])
    # Two-sided bootstrap p-value centered under null
    centered = boot_diffs - boot_diffs.mean()
    p_val = float(np.mean(np.abs(centered) >= abs(diff)))
    return {
        "treatment": t_ratio,
        "control": c_ratio,
        "abs_diff": float(diff),
        "rel_lift_pct": float(rel_lift),
        "p_value": p_val,
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
    }


def run_full_experiment_analysis(con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Run complete A/B test diagnostics, hypothesis tests, and weekly novelty analysis."""
    user_df = con.execute(
        """
        WITH pre AS (
            SELECT customer_id, COUNT(*) AS pre_orders, SUM(gmv) AS pre_gmv
            FROM orders_clean
            WHERE NOT is_post_launch
            GROUP BY customer_id
        ),
        night AS (
            SELECT
                customer_id,
                COUNT(*) AS night_orders,
                SUM(gmv) AS night_gmv,
                SUM(net_gmv) AS night_net_gmv,
                SUM(delivery_fee) AS night_fee,
                SUM(discount) AS night_discount,
                SUM(contribution_margin) AS night_cm,
                SUM(net_revenue - rider_cost - packaging_cost) AS night_var_cm
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY customer_id
        )
        SELECT
            e.customer_id,
            e.experiment_group,
            c.city,
            date_diff('day', c.signup_date, DATE '2026-09-28') AS tenure_days,
            COALESCE(p.pre_orders, 0) AS pre_orders,
            COALESCE(p.pre_gmv, 0.0) AS pre_gmv,
            COALESCE(n.night_orders, 0) AS night_orders,
            COALESCE(n.night_gmv, 0.0) AS night_gmv,
            COALESCE(n.night_net_gmv, 0.0) AS night_net_gmv,
            COALESCE(n.night_fee, 0.0) AS night_fee,
            COALESCE(n.night_discount, 0.0) AS night_discount,
            COALESCE(n.night_cm, 0.0) AS night_cm,
            COALESCE(n.night_var_cm, 0.0) AS night_var_cm
        FROM dim_experiment e
        JOIN dim_customers c ON e.customer_id = c.customer_id
        LEFT JOIN pre p ON e.customer_id = p.customer_id
        LEFT JOIN night n ON e.customer_id = n.customer_id
        """
    ).fetchdf()

    treat = user_df[user_df["experiment_group"] == TREATMENT_GROUP]
    ctrl = user_df[user_df["experiment_group"] == CONTROL_GROUP]

    # 1. Sample Ratio Mismatch (SRM) check against 50/50
    srm_chi2, srm_p = stats.chisquare([len(treat), len(ctrl)])

    # 2. City distribution balance (chi-square contingency)
    city_ct = pd.crosstab(user_df["experiment_group"], user_df["city"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # 3. Tenure and pre-launch activity balance (Welch t-tests)
    tenure_t, tenure_p = stats.ttest_ind(treat["tenure_days"], ctrl["tenure_days"], equal_var=False)
    pre_ord_t, pre_ord_p = stats.ttest_ind(treat["pre_orders"], ctrl["pre_orders"], equal_var=False)
    pre_gmv_t, pre_gmv_p = stats.ttest_ind(treat["pre_gmv"], ctrl["pre_gmv"], equal_var=False)

    balance_df = pd.DataFrame(
        [
            {
                "check": "Assigned users (SRM 50/50)",
                "free_delivery": f"{len(treat):,}",
                "control": f"{len(ctrl):,}",
                "test_stat": f"chi2={srm_chi2:.3f}",
                "p_value": round(float(srm_p), 4),
                "balanced": bool(srm_p >= 0.01),
            },
            {
                "check": "City distribution",
                "free_delivery": "4 cities",
                "control": "4 cities",
                "test_stat": f"chi2={city_chi2:.3f}",
                "p_value": round(float(city_p), 4),
                "balanced": bool(city_p >= 0.05),
            },
            {
                "check": "Signup tenure (days)",
                "free_delivery": f"{treat['tenure_days'].mean():.2f}",
                "control": f"{ctrl['tenure_days'].mean():.2f}",
                "test_stat": f"t={tenure_t:.3f}",
                "p_value": round(float(tenure_p), 4),
                "balanced": bool(tenure_p >= 0.05),
            },
            {
                "check": "Pre-launch orders / user",
                "free_delivery": f"{treat['pre_orders'].mean():.4f}",
                "control": f"{ctrl['pre_orders'].mean():.4f}",
                "test_stat": f"t={pre_ord_t:.3f}",
                "p_value": round(float(pre_ord_p), 4),
                "balanced": bool(pre_ord_p >= 0.05),
            },
            {
                "check": "Pre-launch GMV / user (INR)",
                "free_delivery": f"{treat['pre_gmv'].mean():.2f}",
                "control": f"{ctrl['pre_gmv'].mean():.2f}",
                "test_stat": f"t={pre_gmv_t:.3f}",
                "p_value": round(float(pre_gmv_p), 4),
                "balanced": bool(pre_gmv_p >= 0.05),
            },
        ]
    )

    # 4. Primary hypothesis tests
    conv_res = two_proportion_z_test(
        int((treat["night_orders"] >= 1).sum()),
        len(treat),
        int((ctrl["night_orders"] >= 1).sum()),
        len(ctrl),
    )
    freq_res = customer_bootstrap_diff(treat["night_orders"].to_numpy(), ctrl["night_orders"].to_numpy())
    cm_per_user_res = customer_bootstrap_diff(treat["night_cm"].to_numpy(), ctrl["night_cm"].to_numpy())
    var_cm_per_user_res = customer_bootstrap_diff(treat["night_var_cm"].to_numpy(), ctrl["night_var_cm"].to_numpy())

    # Ratio metrics via customer-cluster bootstrap (active night customers)
    t_act = treat[treat["night_orders"] >= 1]
    c_act = ctrl[ctrl["night_orders"] >= 1]
    aov_res = customer_cluster_ratio_bootstrap(
        t_act["night_gmv"].to_numpy(),
        t_act["night_orders"].to_numpy(),
        c_act["night_gmv"].to_numpy(),
        c_act["night_orders"].to_numpy(),
    )
    cm_per_order_res = customer_cluster_ratio_bootstrap(
        t_act["night_cm"].to_numpy(),
        t_act["night_orders"].to_numpy(),
        c_act["night_cm"].to_numpy(),
        c_act["night_orders"].to_numpy(),
    )

    metrics_df = pd.DataFrame(
        [
            {"metric": "Night Conversion Rate (%)", "treatment": conv_res["treatment"] * 100, "control": conv_res["control"] * 100, "abs_diff": conv_res["abs_diff"] * 100, "rel_lift_pct": conv_res["rel_lift_pct"], "ci_low": conv_res["ci_low"] * 100, "ci_high": conv_res["ci_high"] * 100, "p_value": conv_res["p_value"], "method": "Two-proportion z-test"},
            {"metric": "Night Orders / Assigned User", "treatment": freq_res["treatment"], "control": freq_res["control"], "abs_diff": freq_res["abs_diff"], "rel_lift_pct": freq_res["rel_lift_pct"], "ci_low": freq_res["ci_low"], "ci_high": freq_res["ci_high"], "p_value": freq_res["p_value"], "method": "Customer bootstrap + Welch t"},
            {"metric": "Night AOV (INR)", "treatment": aov_res["treatment"], "control": aov_res["control"], "abs_diff": aov_res["abs_diff"], "rel_lift_pct": aov_res["rel_lift_pct"], "ci_low": aov_res["ci_low"], "ci_high": aov_res["ci_high"], "p_value": aov_res["p_value"], "method": "Customer-cluster bootstrap"},
            {"metric": "Night CM / Order (INR)", "treatment": cm_per_order_res["treatment"], "control": cm_per_order_res["control"], "abs_diff": cm_per_order_res["abs_diff"], "rel_lift_pct": cm_per_order_res["rel_lift_pct"], "ci_low": cm_per_order_res["ci_low"], "ci_high": cm_per_order_res["ci_high"], "p_value": cm_per_order_res["p_value"], "method": "Customer-cluster bootstrap"},
            {"metric": "Night CM / Assigned User (INR)", "treatment": cm_per_user_res["treatment"], "control": cm_per_user_res["control"], "abs_diff": cm_per_user_res["abs_diff"], "rel_lift_pct": cm_per_user_res["rel_lift_pct"], "ci_low": cm_per_user_res["ci_low"], "ci_high": cm_per_user_res["ci_high"], "p_value": cm_per_user_res["p_value"], "method": "Customer bootstrap + Welch t"},
            {"metric": "Night Variable CM / User (INR)", "treatment": var_cm_per_user_res["treatment"], "control": var_cm_per_user_res["control"], "abs_diff": var_cm_per_user_res["abs_diff"], "rel_lift_pct": var_cm_per_user_res["rel_lift_pct"], "ci_low": var_cm_per_user_res["ci_low"], "ci_high": var_cm_per_user_res["ci_high"], "p_value": var_cm_per_user_res["p_value"], "method": "Customer bootstrap + Welch t"},
        ]
    )

    # 5. Weekly novelty analysis (Weeks 9-16)
    weekly_raw = con.execute(
        """
        WITH weeks AS (SELECT UNNEST([9,10,11,12,13,14,15,16]) AS week_num),
        gs AS (SELECT experiment_group, COUNT(*) AS assigned_users FROM dim_experiment GROUP BY 1),
        wo AS (
            SELECT week_num, experiment_group,
                   COUNT(*) AS night_orders,
                   COUNT(DISTINCT customer_id) AS converted_users
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY 1, 2
        )
        SELECT
            w.week_num,
            g.experiment_group,
            g.assigned_users,
            COALESCE(wo.night_orders, 0) AS night_orders,
            COALESCE(wo.converted_users, 0) AS converted_users,
            1.0 * COALESCE(wo.night_orders, 0) / g.assigned_users AS orders_per_user,
            100.0 * COALESCE(wo.converted_users, 0) / g.assigned_users AS conversion_pct
        FROM weeks w
        CROSS JOIN gs g
        LEFT JOIN wo ON w.week_num = wo.week_num AND g.experiment_group = wo.experiment_group
        ORDER BY w.week_num, g.experiment_group DESC
        """
    ).fetchdf()

    piv_freq = weekly_raw.pivot(index="week_num", columns="experiment_group", values="orders_per_user").reset_index()
    piv_conv = weekly_raw.pivot(index="week_num", columns="experiment_group", values="conversion_pct").reset_index()
    weekly_novelty = piv_freq.rename(
        columns={TREATMENT_GROUP: "treat_orders_per_user", CONTROL_GROUP: "ctrl_orders_per_user"}
    ).merge(
        piv_conv.rename(columns={TREATMENT_GROUP: "treat_conv_pct", CONTROL_GROUP: "ctrl_conv_pct"}),
        on="week_num",
    )
    weekly_novelty["freq_lift_pct"] = (
        (weekly_novelty["treat_orders_per_user"] - weekly_novelty["ctrl_orders_per_user"])
        / weekly_novelty["ctrl_orders_per_user"]
        * 100.0
    )
    weekly_novelty["conv_lift_pct"] = (
        (weekly_novelty["treat_conv_pct"] - weekly_novelty["ctrl_conv_pct"])
        / weekly_novelty["ctrl_conv_pct"]
        * 100.0
    )

    # Linear trend test on weekly frequency lift
    slope, intercept, r_val, trend_p, std_err = stats.linregress(
        weekly_novelty["week_num"], weekly_novelty["freq_lift_pct"]
    )

    return {
        "balance": balance_df,
        "city_balance": city_ct.reset_index(),
        "metrics": metrics_df,
        "weekly_raw": weekly_raw,
        "weekly_novelty": weekly_novelty,
        "novelty_trend": {
            "slope_pct_pts_per_week": float(slope),
            "r_squared": float(r_val**2),
            "p_value": float(trend_p),
        },
        "user_counts": {
            "free_delivery": int(len(treat)),
            "control": int(len(ctrl)),
            "total": int(len(user_df)),
        },
        "conversion": conv_res,
        "frequency": freq_res,
        "aov": aov_res,
        "cm_per_order": cm_per_order_res,
        "cm_per_user": cm_per_user_res,
    }
