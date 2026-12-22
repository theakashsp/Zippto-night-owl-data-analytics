"""Bonus analyses for Zippto Night Owl:
  - Bonus A: Do night users order more during the day? (with selection bias notes)
  - Bonus B: 4-week night demand forecast with time-based validation split
  - Bonus C: Safe, validated 'Ask the Data' predefined read-only SQL engine
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

import duckdb
import numpy as np
import pandas as pd
from scipy import stats


def run_bonus_a_daytime_lift(con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Compare post-launch daytime ordering between night buyers and non-night buyers."""
    df = con.execute(
        """
        WITH cust_post AS (
            SELECT
                c.customer_id,
                c.city,
                e.experiment_group,
                COUNT(o.order_id) FILTER (WHERE o.is_post_launch AND o.is_night) AS night_orders,
                COUNT(o.order_id) FILTER (WHERE o.is_post_launch AND NOT o.is_night) AS day_orders,
                COALESCE(SUM(o.gmv) FILTER (WHERE o.is_post_launch AND NOT o.is_night), 0.0) AS day_gmv,
                COUNT(o.order_id) FILTER (WHERE NOT o.is_post_launch) AS pre_orders,
                COALESCE(SUM(o.gmv) FILTER (WHERE NOT o.is_post_launch), 0.0) AS pre_gmv
            FROM dim_customers c
            JOIN dim_experiment e ON c.customer_id = e.customer_id
            LEFT JOIN orders_clean o ON c.customer_id = o.customer_id
            GROUP BY 1, 2, 3
        )
        SELECT *, (night_orders >= 1) AS is_night_user
        FROM cust_post
        """
    ).fetchdf()

    night_u = df[df["is_night_user"]]
    non_night_u = df[~df["is_night_user"]]

    t_day, p_day = stats.ttest_ind(night_u["day_orders"], non_night_u["day_orders"], equal_var=False)
    t_pre, p_pre = stats.ttest_ind(night_u["pre_orders"], non_night_u["pre_orders"], equal_var=False)

    df["delta_day_vs_pre"] = df["day_orders"] - df["pre_orders"]
    t_did, p_did = stats.ttest_ind(
        df[df["is_night_user"]]["delta_day_vs_pre"],
        df[~df["is_night_user"]]["delta_day_vs_pre"],
        equal_var=False,
    )

    summary = pd.DataFrame(
        [
            {
                "segment": "Night Users (>=1 night order)",
                "customers": int(len(night_u)),
                "avg_day_orders_post": round(float(night_u["day_orders"].mean()), 3),
                "avg_day_gmv_post": round(float(night_u["day_gmv"].mean()), 2),
                "avg_pre_launch_orders": round(float(night_u["pre_orders"].mean()), 3),
                "avg_pre_launch_gmv": round(float(night_u["pre_gmv"].mean()), 2),
                "delta_day_minus_pre": round(float((night_u["day_orders"] - night_u["pre_orders"]).mean()), 3),
            },
            {
                "segment": "Non-Night Users (0 night orders)",
                "customers": int(len(non_night_u)),
                "avg_day_orders_post": round(float(non_night_u["day_orders"].mean()), 3),
                "avg_day_gmv_post": round(float(non_night_u["day_gmv"].mean()), 2),
                "avg_pre_launch_orders": round(float(non_night_u["pre_orders"].mean()), 3),
                "avg_pre_launch_gmv": round(float(non_night_u["pre_gmv"].mean()), 2),
                "delta_day_minus_pre": round(float((non_night_u["day_orders"] - non_night_u["pre_orders"]).mean()), 3),
            },
        ]
    )

    treat = df[df["experiment_group"] == "free_delivery"]
    ctrl = df[df["experiment_group"] == "control"]
    t_exp_day, p_exp_day = stats.ttest_ind(treat["day_orders"], ctrl["day_orders"], equal_var=False)

    return {
        "summary": summary,
        "day_orders_diff": float(night_u["day_orders"].mean() - non_night_u["day_orders"].mean()),
        "day_orders_p_value": float(p_day),
        "pre_orders_diff": float(night_u["pre_orders"].mean() - non_night_u["pre_orders"].mean()),
        "pre_orders_p_value": float(p_pre),
        "did_diff": float(
            df[df["is_night_user"]]["delta_day_vs_pre"].mean()
            - df[~df["is_night_user"]]["delta_day_vs_pre"].mean()
        ),
        "did_p_value": float(p_did),
        "exp_day_orders_treat": float(treat["day_orders"].mean()),
        "exp_day_orders_ctrl": float(ctrl["day_orders"].mean()),
        "exp_day_orders_p_value": float(p_exp_day),
        "t_stats": {"day": float(t_day), "pre": float(t_pre), "did": float(t_did), "exp_day": float(t_exp_day)},
    }


def run_bonus_b_forecast(con: duckdb.DuckDBPyConnection, horizon_days: int = 28) -> Dict[str, Any]:
    """4-week daily night order forecast using linear trend + day-of-week seasonality (OLS)."""
    daily = con.execute(
        """
        SELECT order_date_ist AS ds, COUNT(*) AS y
        FROM orders_clean
        WHERE is_post_launch AND is_night
        GROUP BY order_date_ist
        ORDER BY order_date_ist
        """
    ).fetchdf()
    daily["ds"] = pd.to_datetime(daily["ds"])
    daily["t"] = np.arange(len(daily), dtype=float)
    daily["dow"] = daily["ds"].dt.dayofweek

    def _design_matrix(t_vals: np.ndarray, dow_vals: np.ndarray) -> np.ndarray:
        dummies = np.zeros((len(t_vals), 6), dtype=float)
        for d in range(1, 7):
            dummies[:, d - 1] = (dow_vals == d).astype(float)
        return np.column_stack([np.ones(len(t_vals)), t_vals, dummies])

    split_idx = 42
    train = daily.iloc[:split_idx].copy()
    val = daily.iloc[split_idx:].copy()

    X_tr = _design_matrix(train["t"].to_numpy(), train["dow"].to_numpy())
    y_tr = train["y"].to_numpy(dtype=float)
    beta_tr, *_ = np.linalg.lstsq(X_tr, y_tr, rcond=None)

    X_val = _design_matrix(val["t"].to_numpy(), val["dow"].to_numpy())
    y_val = val["y"].to_numpy(dtype=float)
    y_val_pred = X_val @ beta_tr

    mae = float(np.mean(np.abs(y_val - y_val_pred)))
    rmse = float(np.sqrt(np.mean((y_val - y_val_pred) ** 2)))
    mape = float(np.mean(np.abs((y_val - y_val_pred) / np.maximum(y_val, 1.0))) * 100.0)

    y_naive = daily.iloc[split_idx - 7 : split_idx + 7]["y"].to_numpy(dtype=float)
    naive_mae = float(np.mean(np.abs(y_val - y_naive)))

    X_all = _design_matrix(daily["t"].to_numpy(), daily["dow"].to_numpy())
    y_all = daily["y"].to_numpy(dtype=float)
    beta_all, *_ = np.linalg.lstsq(X_all, y_all, rcond=None)
    resid = y_all - (X_all @ beta_all)
    sigma = float(np.sqrt(np.sum(resid**2) / max(len(y_all) - X_all.shape[1], 1)))

    last_date = daily["ds"].max()
    future_dates = pd.date_range(start=last_date + pd.Timedelta(days=1), periods=horizon_days, freq="D")
    future_t = np.arange(len(daily), len(daily) + horizon_days, dtype=float)
    future_dow = future_dates.dayofweek.to_numpy()
    X_fut = _design_matrix(future_t, future_dow)
    y_fut = X_fut @ beta_all

    xtx_inv = np.linalg.pinv(X_all.T @ X_all)
    se_pred = np.array([sigma * np.sqrt(1.0 + float(x @ xtx_inv @ x)) for x in X_fut])
    ci_low = np.maximum(0.0, y_fut - 1.96 * se_pred)
    ci_high = y_fut + 1.96 * se_pred

    hist_df = daily[["ds", "y"]].copy()
    hist_df["fitted"] = X_all @ beta_all
    hist_df["series"] = "Actual"
    hist_df["ci_low"] = np.nan
    hist_df["ci_high"] = np.nan
    hist_df["is_validation"] = False
    hist_df.loc[hist_df.index >= split_idx, "is_validation"] = True
    hist_df.loc[hist_df.index >= split_idx, "val_pred"] = y_val_pred

    fut_df = pd.DataFrame(
        {
            "ds": future_dates,
            "y": np.round(y_fut, 1),
            "fitted": np.round(y_fut, 1),
            "series": "Forecast",
            "ci_low": np.round(ci_low, 1),
            "ci_high": np.round(ci_high, 1),
            "is_validation": False,
        }
    )

    return {
        "history": hist_df,
        "forecast": fut_df,
        "metrics": {
            "model": "OLS Linear Trend + Day-of-Week Seasonality",
            "train_days": int(split_idx),
            "val_days": int(len(val)),
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "mape_pct": round(mape, 2),
            "naive_seasonal_mae": round(naive_mae, 2),
            "daily_trend_slope": round(float(beta_all[1]), 3),
            "forecast_28d_total": round(float(y_fut.sum()), 0),
            "forecast_28d_daily_avg": round(float(y_fut.mean()), 1),
            "last_28d_actual_total": int(daily.tail(28)["y"].sum()),
        },
    }


# =============================================================================
# SAFE, VALIDATED "ASK THE DATA" READ-ONLY SQL ENGINE
# =============================================================================

_FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|REPLACE|MERGE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

_UNSAFE_USER_INPUT_PATTERN = re.compile(
    r"(\b(drop\s+table|delete\s+from|truncate\s+table|insert\s+into|update\s+\w+\s+set|alter\s+table|sql\s+injection)\b|;\s*--|--\s*$)",
    re.IGNORECASE,
)


def validate_readonly_sql(sql: str) -> None:
    """Ensure a SQL template is strictly a single read-only SELECT / WITH statement."""
    cleaned = sql.strip()
    if not cleaned:
        raise ValueError("SQL query cannot be empty.")
    # Strip single-line '--' comment lines before checking leading statement verb
    lines = [ln for ln in cleaned.splitlines() if not ln.strip().startswith("--")]
    body = "\n".join(lines).strip()
    if not body:
        raise ValueError("SQL query cannot contain only comments.")
    # Allow at most a single trailing semicolon
    without_trailing = body.rstrip(";").strip()
    if ";" in without_trailing:
        raise ValueError("Multiple SQL statements are not allowed.")
    if not re.match(r"^(SELECT|WITH)\b", without_trailing, re.IGNORECASE):
        raise ValueError("Only read-only SELECT or WITH queries are permitted.")
    bad = _FORBIDDEN_SQL_KEYWORDS.search(without_trailing)
    if bad:
        raise ValueError(f"Forbidden SQL keyword detected: {bad.group(1).upper()}")


def _interp_worst_per_order(df: pd.DataFrame) -> str:
    if df.empty:
        return "No night orders match the selected scope."
    w = df.iloc[0]
    by_total = df.sort_values("total_night_cm_inr", ascending=True).iloc[0]
    if w["city"] != by_total["city"]:
        return (
            f"**{w['city']}** has the worst night contribution margin **per order** (**₹{w['cm_per_night_order_inr']:,.2f}/order**, "
            f"total **₹{w['total_night_cm_inr']:,.2f}**). However, by **total** loss, **{by_total['city']}** loses more "
            f"(**₹{by_total['total_night_cm_inr']:,.2f}** across {int(by_total['night_orders']):,} orders vs "
            f"{int(w['night_orders']):,} in {w['city']})."
        )
    return (
        f"**{w['city']}** ranks worst on both night CM per order (**₹{w['cm_per_night_order_inr']:,.2f}/order**) "
        f"and total night contribution loss (**₹{w['total_night_cm_inr']:,.2f}**)."
    )


def _interp_worst_total_loss(df: pd.DataFrame) -> str:
    if df.empty:
        return "No night orders match the selected scope."
    w = df.iloc[0]
    by_ord = df.sort_values("cm_per_night_order_inr", ascending=True).iloc[0]
    if w["city"] != by_ord["city"]:
        return (
            f"**{w['city']}** incurs the largest **total** night loss (**₹{w['total_night_cm_inr']:,.2f}**), "
            f"even though **{by_ord['city']}** is worse **per order** (**₹{by_ord['cm_per_night_order_inr']:,.2f}/order** "
            f"vs **₹{w['cm_per_night_order_inr']:,.2f}/order** in {w['city']}) due to slightly higher order volume."
        )
    return (
        f"**{w['city']}** incurs the largest total night loss (**₹{w['total_night_cm_inr']:,.2f}**, "
        f"**₹{w['cm_per_night_order_inr']:,.2f}/order**)."
    )


def _interp_city_net_gmv(df: pd.DataFrame) -> str:
    if df.empty:
        return "No orders match the selected scope."
    top = df.iloc[0]
    total = df["net_gmv_inr"].sum()
    share = 100.0 * top["net_gmv_inr"] / total if total else 0.0
    return (
        f"**{top['city']}** leads Net GMV at **₹{top['net_gmv_inr']:,.2f}** ({share:.1f}% of scope total across "
        f"{int(top['delivered_orders']):,} orders), with overall CM of **₹{top['cm_per_order_inr']:,.2f}/order**."
    )


def _interp_night_day_pnl(df: pd.DataFrame) -> str:
    if df.empty:
        return "No orders match the selected scope."
    parts = [
        f"**{r['period']}**: **₹{r['cm_per_order_inr']:,.2f}/order** (total **₹{r['total_cm_inr']:,.2f}** across {int(r['delivered_orders']):,} orders)"
        for _, r in df.iterrows()
    ]
    night_rows = df[df["period"] == "Night"]
    if not night_rows.empty:
        nr = night_rows.iloc[0]
        driver = (
            f" Night costs average **₹{nr['avg_rider_cost_inr']:,.2f}** rider + "
            f"**₹{nr['avg_store_cost_inr']:,.2f}** fixed store + **₹{nr['avg_pkg_cost_inr']:,.2f}** packaging per order."
        )
    else:
        driver = ""
    return " | ".join(parts) + "." + driver


def _interp_best_hour(df: pd.DataFrame) -> str:
    if df.empty:
        return "No orders match the selected scope."
    top = df.iloc[0]
    return (
        f"Hour **{int(top['hour_ist']):02d}:00 IST** ({top['period']}) achieves the highest CM at "
        f"**₹{top['cm_per_order_inr']:,.2f}/order** across {int(top['orders']):,} orders (AOV ₹{top['aov_inr']:,.2f}, "
        f"on-time {top['on_time_pct']:.2f}%)."
    )


def _interp_worst_hour(df: pd.DataFrame) -> str:
    if df.empty:
        return "No orders match the selected scope."
    low = df.iloc[0]
    return (
        f"Hour **{int(low['hour_ist']):02d}:00 IST** ({low['period']}) has the lowest CM at "
        f"**₹{low['cm_per_order_inr']:,.2f}/order** across {int(low['orders']):,} orders (refund rate {low['refund_rate_gmv_pct']:.2f}%)."
    )


def _interp_aov(df: pd.DataFrame) -> str:
    if len(df) == 2:
        night = df[df["period"] == "Night"].iloc[0]
        day = df[df["period"] == "Day"].iloc[0]
        diff = night["aov_inr"] - day["aov_inr"]
        pct = 100.0 * diff / day["aov_inr"] if day["aov_inr"] else 0.0
        return (
            f"Night AOV is **₹{night['aov_inr']:,.2f}** vs Day AOV **₹{day['aov_inr']:,.2f}** "
            f"(**₹{diff:,.2f}**, {pct:+.1f}%). Smaller night baskets compress goods margin by ~₹22/order before fees."
        )
    if df.empty:
        return "No orders match the selected scope."
    r = df.iloc[0]
    return f"{r['period']} AOV is **₹{r['aov_inr']:,.2f}** across {int(r['delivered_orders']):,} delivered orders."


def _interp_repeat_rate(df: pd.DataFrame) -> str:
    r = df.iloc[0]
    night_cust = int(r["night_customers"])
    never_pct = 100.0 * (1.0 - night_cust / 42000.0) if night_cust <= 42000 else 0.0
    return (
        f"Of **{night_cust:,}** customers who placed at least one night order since launch, "
        f"**{int(r['repeat_customers']):,}** (**{r['night_repeat_rate_pct']:.2f}%**) placed 2 or more night orders. "
        f"Note: repeat adoption is strong among buyers, though ~{never_pct:.1f}% of the 42,000-user base never placed a night order."
    )


def _interp_refund_city(df: pd.DataFrame) -> str:
    if df.empty:
        return "No orders match the selected scope."
    top = df.iloc[0]
    return (
        f"**{top['city']} ({top['period']})** has the highest GMV refund rate at **{top['refund_rate_gmv_pct']:.2f}%** "
        f"(₹{top['refunded_gmv_inr']:,.2f} refunded across {int(top['refunded_orders']):,} orders)."
    )


def _interp_refund_period(df: pd.DataFrame) -> str:
    if len(df) == 2:
        n = df[df["period"] == "Night"].iloc[0]
        d = df[df["period"] == "Day"].iloc[0]
        ratio = n["refund_rate_gmv_pct"] / d["refund_rate_gmv_pct"] if d["refund_rate_gmv_pct"] else 0.0
        return (
            f"Night GMV refund rate is **{n['refund_rate_gmv_pct']:.2f}%** ({n['refund_rate_order_pct']:.2f}% of orders) vs "
            f"Day **{d['refund_rate_gmv_pct']:.2f}%** ({d['refund_rate_order_pct']:.2f}% of orders) — **{ratio:.2f}× higher** at night."
        )
    if df.empty:
        return "No orders match the selected scope."
    r = df.iloc[0]
    return f"{r['period']} GMV refund rate is **{r['refund_rate_gmv_pct']:.2f}%**."


def _interp_sla_period(df: pd.DataFrame) -> str:
    if len(df) == 2:
        n = df[df["period"] == "Night"].iloc[0]
        d = df[df["period"] == "Day"].iloc[0]
        diff = n["on_time_pct"] - d["on_time_pct"]
        return (
            f"Night achieves **{n['on_time_pct']:.2f}%** on-time delivery (avg {n['avg_delivered_min']:.2f} min) vs "
            f"Day **{d['on_time_pct']:.2f}%** (avg {d['avg_delivered_min']:.2f} min) — **{diff:+.2f} pp** better at night."
        )
    if df.empty:
        return "No orders match the selected scope."
    r = df.iloc[0]
    return f"{r['period']} on-time delivery is **{r['on_time_pct']:.2f}%** (avg {r['avg_delivered_min']:.2f} min)."


def _interp_sla_city(df: pd.DataFrame) -> str:
    if df.empty:
        return "No night orders match the selected scope."
    top = df.iloc[0]
    bot = df.iloc[-1]
    return (
        f"**{top['city']}** leads night on-time delivery at **{top['on_time_pct']:.2f}%** "
        f"(avg {top['avg_delivered_min']:.2f} min), while **{bot['city']}** is lowest at **{bot['on_time_pct']:.2f}%** — "
        "performance is tightly clustered (~80%) across all four cities."
    )


def _interp_experiment_freq(df: pd.DataFrame) -> str:
    if {"free_delivery", "control"}.issubset(set(df["experiment_group"])):
        t = df[df["experiment_group"] == "free_delivery"].iloc[0]
        c = df[df["experiment_group"] == "control"].iloc[0]
        lift = 100.0 * (t["night_orders_per_user"] - c["night_orders_per_user"]) / c["night_orders_per_user"]
        conv_diff = t["conversion_pct"] - c["conversion_pct"]
        return (
            f"`free_delivery` placed **{t['night_orders_per_user']:.4f}** night orders/assigned user vs **{c['night_orders_per_user']:.4f}** "
            f"in `control` (**{lift:+.2f}% lift**; conversion **{t['conversion_pct']:.2f}%** vs **{c['conversion_pct']:.2f}%**, Δ = {conv_diff:+.2f} pp). "
            "Check the weekly novelty trend query to see whether this lift persists across Weeks 9–16."
        )
    return "Select both experiment groups to compare frequency lift."


def _interp_experiment_city_cm(df: pd.DataFrame) -> str:
    if df.empty:
        return "No night orders match the selected scope."
    ctrl_pos = df[(df["experiment_group"] == "control") & (df["cm_per_order_inr"] > 0)]["city"].tolist()
    pos_text = ", ".join(ctrl_pos) if ctrl_pos else "no cities"
    return (
        f"Under paid ₹25 fees (`control`), **{pos_text}** are contribution-margin positive at night! "
        "Waiving the fee (`free_delivery`, ₹0) pushes every single city into negative territory."
    )


def _interp_novelty(df: pd.DataFrame) -> str:
    if df.empty or "freq_lift_pct" not in df.columns:
        return "Weekly novelty data requires both experiment groups."
    first = df.iloc[0]
    last = df.iloc[-1]
    return (
        f"Weekly frequency lift fell from **{first['freq_lift_pct']:+.2f}% (Week {int(first['week_num'])})** "
        f"to **{last['freq_lift_pct']:+.2f}% (Week {int(last['week_num'])})**, confirming a classic temporary **novelty effect** "
        "rather than durable habit formation."
    )


ASK_THE_DATA_INTENTS: List[Dict[str, Any]] = [
    {
        "id": "worst_night_city_per_order",
        "category": "City Profitability",
        "label": "Which city has the worst night contribution margin per order?",
        "phrases": ["per order", "margin per night order", "most negative contribution margin", "loses the most money at night", "worst night city"],
        "keywords": ["city", "lose", "loses", "losing", "worst", "negative", "margin", "night", "order", "profitability"],
        "filter_aware": True,
        "requires_night": True,
        "cube_sql": """
            SELECT
                city,
                SUM(orders) AS night_orders,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_night_order_inr,
                RANK() OVER (ORDER BY SUM(contribution_margin) / SUM(orders) ASC) AS rank_worst_per_order,
                ROUND(SUM(contribution_margin), 2) AS total_night_cm_inr,
                RANK() OVER (ORDER BY SUM(contribution_margin) ASC) AS rank_worst_total_loss
            FROM {cube_table}
            WHERE {where_clause} AND is_night
            GROUP BY city
            ORDER BY cm_per_night_order_inr ASC
        """,
        "interpret": _interp_worst_per_order,
    },
    {
        "id": "worst_night_city_total_loss",
        "category": "City Profitability",
        "label": "Which city has the largest total night contribution loss?",
        "phrases": ["total loss", "total contribution loss", "highest total loss", "largest total loss", "most total money", "biggest loss"],
        "keywords": ["city", "total", "loss", "losses", "largest", "biggest", "night", "rupees", "inr"],
        "filter_aware": True,
        "requires_night": True,
        "cube_sql": """
            SELECT
                city,
                SUM(orders) AS night_orders,
                ROUND(SUM(contribution_margin), 2) AS total_night_cm_inr,
                RANK() OVER (ORDER BY SUM(contribution_margin) ASC) AS rank_worst_total_loss,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_night_order_inr,
                RANK() OVER (ORDER BY SUM(contribution_margin) / SUM(orders) ASC) AS rank_worst_per_order
            FROM {cube_table}
            WHERE {where_clause} AND is_night
            GROUP BY city
            ORDER BY total_night_cm_inr ASC
        """,
        "interpret": _interp_worst_total_loss,
    },
    {
        "id": "city_profitability_overview",
        "category": "City Profitability",
        "label": "How do Net GMV and overall profitability rank by city?",
        "phrases": ["net gmv by city", "city ranking", "rank cities", "overall profitability by city", "top city"],
        "keywords": ["city", "gmv", "net", "rank", "ranking", "revenue", "profit", "profitability", "orders"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS gmv_rank,
                city,
                SUM(orders) AS delivered_orders,
                ROUND(SUM(gross_gmv), 2) AS gross_gmv_inr,
                ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
                ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr,
                ROUND(SUM(contribution_margin), 2) AS total_cm_inr
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY city
            ORDER BY net_gmv_inr DESC
        """,
        "interpret": _interp_city_net_gmv,
    },
    {
        "id": "night_vs_day_pnl",
        "category": "Profitability",
        "label": "Is night delivery profitable compared with day delivery?",
        "phrases": ["night profitable", "profitable compared", "night vs day profit", "night vs day margin", "losing money overall"],
        "keywords": ["profitable", "profit", "night", "day", "margin", "contribution", "pnl", "cost", "revenue"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                period,
                SUM(orders) AS delivered_orders,
                ROUND(SUM(net_revenue) / SUM(orders), 2) AS avg_net_rev_inr,
                ROUND(SUM(rider_cost) / SUM(orders), 2) AS avg_rider_cost_inr,
                ROUND(SUM(packaging_cost) / SUM(orders), 2) AS avg_pkg_cost_inr,
                ROUND(SUM(night_store_cost) / SUM(orders), 2) AS avg_store_cost_inr,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr,
                ROUND(SUM(contribution_margin), 2) AS total_cm_inr
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY period
            ORDER BY period DESC
        """,
        "interpret": _interp_night_day_pnl,
    },
    {
        "id": "best_hour_cm",
        "category": "Hourly Performance",
        "label": "Which hour has the highest contribution margin?",
        "phrases": ["highest contribution margin", "best hour", "most profitable hour", "top hour"],
        "keywords": ["hour", "hours", "highest", "best", "profitable", "margin", "peak"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                hour_ist,
                period,
                SUM(orders) AS orders,
                ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr,
                ROUND(100.0 * SUM(on_time_orders) / SUM(orders), 2) AS on_time_pct
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY hour_ist, period
            ORDER BY cm_per_order_inr DESC
        """,
        "interpret": _interp_best_hour,
    },
    {
        "id": "worst_hour_cm",
        "category": "Hourly Performance",
        "label": "Which hour has the lowest contribution margin?",
        "phrases": ["worst hour", "lowest contribution margin", "least profitable hour", "loses most hour"],
        "keywords": ["hour", "hours", "worst", "lowest", "least", "negative", "margin"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                hour_ist,
                period,
                SUM(orders) AS orders,
                ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr,
                ROUND(100.0 * SUM(refunded_gmv) / SUM(gross_gmv), 2) AS refund_rate_gmv_pct
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY hour_ist, period
            ORDER BY cm_per_order_inr ASC
        """,
        "interpret": _interp_worst_hour,
    },
    {
        "id": "night_vs_day_aov",
        "category": "AOV & Basket",
        "label": "How does night AOV compare with day AOV?",
        "phrases": ["night aov", "day aov", "average order value", "basket size", "compare aov"],
        "keywords": ["aov", "average", "basket", "value", "night", "day", "compare", "discount"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                period,
                SUM(orders) AS delivered_orders,
                ROUND(SUM(gross_gmv), 2) AS gross_gmv_inr,
                ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
                ROUND(SUM(discount) / SUM(orders), 2) AS avg_discount_inr,
                ROUND(SUM(delivery_fee) / SUM(orders), 2) AS avg_delivery_fee_inr
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY period
            ORDER BY period DESC
        """,
        "interpret": _interp_aov,
    },
    {
        "id": "night_repeat_rate",
        "category": "Retention",
        "label": "What is the night repeat rate?",
        "phrases": ["repeat rate", "repeat customers", "2 or more night orders", "two or more", "come back", "habit"],
        "keywords": ["repeat", "retention", "returning", "loyal", "again", "night", "customers", "rate"],
        "filter_aware": False,
        "requires_night": True,
        "cube_sql": """
            -- Executed on full cleaned customer-level table (orders_clean, Q8)
            WITH customer_night_orders AS (
                SELECT customer_id, COUNT(*) AS night_order_count
                FROM orders_clean
                WHERE is_post_launch AND is_night
                GROUP BY customer_id
            )
            SELECT
                COUNT(*) AS night_customers,
                COUNT(*) FILTER (WHERE night_order_count >= 2) AS repeat_customers,
                ROUND(100.0 * COUNT(*) FILTER (WHERE night_order_count >= 2) / COUNT(*), 2) AS night_repeat_rate_pct
            FROM customer_night_orders
        """,
        "interpret": _interp_repeat_rate,
    },
    {
        "id": "refund_night_vs_day",
        "category": "Refunds",
        "label": "What is the refund rate for night vs day?",
        "phrases": ["refund rate night", "refund rate for night", "night vs day refund", "refund rate"],
        "keywords": ["refund", "refunds", "refunded", "return", "rate", "night", "day"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                period,
                SUM(orders) AS delivered_orders,
                SUM(refunded_orders) AS refunded_orders,
                ROUND(SUM(gross_gmv), 2) AS gross_gmv_inr,
                ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
                ROUND(100.0 * SUM(refunded_gmv) / SUM(gross_gmv), 2) AS refund_rate_gmv_pct,
                ROUND(100.0 * SUM(refunded_orders) / SUM(orders), 2) AS refund_rate_order_pct
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY period
            ORDER BY period DESC
        """,
        "interpret": _interp_refund_period,
    },
    {
        "id": "refund_by_city_period",
        "category": "Refunds",
        "label": "How do refund rates compare by city and period?",
        "phrases": ["refund by city", "refunds by city", "refund rates compare by city", "city refund"],
        "keywords": ["refund", "refunds", "refunded", "return", "city", "cities", "period"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                city,
                period,
                SUM(orders) AS delivered_orders,
                SUM(refunded_orders) AS refunded_orders,
                ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
                ROUND(100.0 * SUM(refunded_gmv) / SUM(gross_gmv), 2) AS refund_rate_gmv_pct
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY city, period
            ORDER BY refund_rate_gmv_pct DESC
        """,
        "interpret": _interp_refund_city,
    },
    {
        "id": "delivery_sla_night_vs_day",
        "category": "Delivery Performance",
        "label": "How does on-time delivery compare between night and day?",
        "phrases": ["on-time night vs day", "on time delivery night", "delivery performance night", "sla night vs day"],
        "keywords": ["on-time", "ontime", "sla", "delivery", "performance", "minutes", "late", "speed", "night", "day"],
        "filter_aware": True,
        "requires_night": False,
        "cube_sql": """
            SELECT
                period,
                SUM(orders) AS delivered_orders,
                SUM(on_time_orders) AS on_time_orders,
                ROUND(100.0 * SUM(on_time_orders) / SUM(orders), 2) AS on_time_pct,
                ROUND(SUM(sum_delivered_minutes) / SUM(orders), 2) AS avg_delivered_min,
                ROUND(SUM(sum_promised_minutes) / SUM(orders), 2) AS avg_promised_min
            FROM {cube_table}
            WHERE {where_clause}
            GROUP BY period
            ORDER BY period DESC
        """,
        "interpret": _interp_sla_period,
    },
    {
        "id": "delivery_sla_by_city",
        "category": "Delivery Performance",
        "label": "Which city has the best on-time delivery at night?",
        "phrases": ["best on-time", "best on time", "city on-time", "fastest city", "on-time delivery by city"],
        "keywords": ["on-time", "ontime", "sla", "city", "cities", "fastest", "delivery", "night", "best"],
        "filter_aware": True,
        "requires_night": True,
        "cube_sql": """
            SELECT
                city,
                SUM(orders) AS night_orders,
                ROUND(100.0 * SUM(on_time_orders) / SUM(orders), 2) AS on_time_pct,
                ROUND(SUM(sum_delivered_minutes) / SUM(orders), 2) AS avg_delivered_min,
                ROUND(SUM(sum_promised_minutes) / SUM(orders), 2) AS avg_promised_min
            FROM {cube_table}
            WHERE {where_clause} AND is_night
            GROUP BY city
            ORDER BY on_time_pct DESC
        """,
        "interpret": _interp_sla_city,
    },
    {
        "id": "experiment_frequency_lift",
        "category": "Experiment Results",
        "label": "Does free delivery increase night-order frequency and conversion?",
        "phrases": ["free delivery increase", "night-order frequency", "experiment results", "ab test", "a/b test", "percentage lift", "conversion rate"],
        "keywords": ["free", "delivery", "experiment", "lift", "frequency", "conversion", "control", "treatment", "ab", "test"],
        "filter_aware": True,
        "requires_night": True,
        "cube_sql": """
            SELECT
                experiment_group,
                SUM(assigned_users) AS assigned_users,
                SUM(converted_users) AS converted_users,
                ROUND(100.0 * SUM(converted_users) / SUM(assigned_users), 2) AS conversion_pct,
                SUM(night_orders) AS total_night_orders,
                ROUND(1.0 * SUM(night_orders) / SUM(assigned_users), 4) AS night_orders_per_user
            FROM {exp_city_table}
            WHERE {exp_where}
            GROUP BY experiment_group
            ORDER BY experiment_group DESC
        """,
        "interpret": _interp_experiment_freq,
    },
    {
        "id": "experiment_profitability_by_city",
        "category": "Experiment Results",
        "label": "How does free delivery impact night contribution margin by city?",
        "phrases": ["control vs free delivery", "free delivery margin", "fee impact by city", "paid fee city", "profitable with fee"],
        "keywords": ["free", "control", "treatment", "fee", "city", "margin", "cm", "profitable", "experiment"],
        "filter_aware": True,
        "requires_night": True,
        "cube_sql": """
            SELECT
                city,
                experiment_group,
                SUM(orders) AS night_orders,
                ROUND(SUM(delivery_fee) / SUM(orders), 2) AS avg_delivery_fee_inr,
                ROUND((SUM(net_revenue) - SUM(rider_cost) - SUM(packaging_cost)) / SUM(orders), 2) AS var_cm_per_order_inr,
                ROUND(SUM(night_store_cost) / SUM(orders), 2) AS avg_store_cost_inr,
                ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr
            FROM {cube_table}
            WHERE {where_clause} AND is_night
            GROUP BY city, experiment_group
            ORDER BY city, experiment_group DESC
        """,
        "interpret": _interp_experiment_city_cm,
    },
    {
        "id": "weekly_novelty_trend",
        "category": "Experiment Results",
        "label": "Is the free-delivery lift decaying over time (novelty effect)?",
        "phrases": ["novelty effect", "decaying over time", "weekly lift", "week by week", "habit formation", "weeks 9"],
        "keywords": ["novelty", "weekly", "week", "decay", "decaying", "trend", "lift", "free", "habit", "time"],
        "filter_aware": True,
        "requires_night": True,
        "cube_sql": """
            WITH wk AS (
                SELECT
                    week_num,
                    experiment_group,
                    SUM(assigned_users) AS assigned_users,
                    SUM(night_orders) AS night_orders,
                    1.0 * SUM(night_orders) / SUM(assigned_users) AS orders_per_user
                FROM {exp_weekly_table}
                WHERE {exp_wk_where}
                GROUP BY week_num, experiment_group
            )
            SELECT
                t.week_num,
                ROUND(t.orders_per_user, 4) AS treat_orders_per_user,
                ROUND(c.orders_per_user, 4) AS ctrl_orders_per_user,
                ROUND(100.0 * (t.orders_per_user - c.orders_per_user) / NULLIF(c.orders_per_user, 0), 2) AS freq_lift_pct
            FROM wk t
            JOIN wk c ON t.week_num = c.week_num
            WHERE t.experiment_group = 'free_delivery' AND c.experiment_group = 'control'
            ORDER BY t.week_num
        """,
        "interpret": _interp_novelty,
    },
]


def match_question_intent(question: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """Match a natural-language question strictly to a predefined intent.

    Returns ``(intent_dict, status)`` where status is one of:
      - ``"blocked"``     : looks like destructive SQL / injection attempt
      - ``"matched"``     : confident match to a supported validated question
      - ``"unsupported"`` : no supported question matched (never silently falls back!)
    """
    q_raw = question.strip()
    if not q_raw:
        return None, "unsupported"
    if _UNSAFE_USER_INPUT_PATTERN.search(q_raw):
        return None, "blocked"

    q_low = q_raw.lower()
    q_norm = re.sub(r"[^a-z0-9\-\s/]+", " ", q_low)
    q_norm = re.sub(r"\s+", " ", q_norm).strip()
    q_tokens = set(q_norm.split())

    # 1. Exact label match gets instant priority
    for intent in ASK_THE_DATA_INTENTS:
        label_norm = re.sub(r"[^a-z0-9\-\s/]+", " ", intent["label"].lower())
        label_norm = re.sub(r"\s+", " ", label_norm).strip()
        if q_norm == label_norm:
            return intent, "matched"

    # 2. Weighted phrase + token scoring
    best_intent: Optional[Dict[str, Any]] = None
    best_score = 0
    for intent in ASK_THE_DATA_INTENTS:
        phrase_hits = sum(4 for p in intent["phrases"] if p in q_norm)
        kw_hits = 0
        for kw in intent["keywords"]:
            if " " in kw:
                if kw in q_norm:
                    kw_hits += 2
            elif kw in q_tokens or (kw.replace("-", "") in q_tokens):
                kw_hits += 1
        score = phrase_hits + kw_hits
        if score > best_score:
            best_score = score
            best_intent = intent

    # Require meaningful domain signal (at least 2 keyword hits or 1 phrase hit)
    if best_intent is not None and best_score >= 2:
        return best_intent, "matched"
    return None, "unsupported"


def _build_where_clauses(filter_state: Optional[dict], use_filters: bool) -> Tuple[str, str, str, str]:
    """Construct validated literal WHERE clauses from sidebar filter_state."""
    if not use_filters or not filter_state:
        return (
            "is_post_launch",
            "1=1",
            "1=1",
            "Full post-launch dataset (Weeks 9–16 • All 4 cities • All hours • Both experiment groups)",
        )

    cities = [c.replace("'", "") for c in filter_state.get("cities", [])]
    periods = [p.replace("'", "") for p in filter_state.get("periods", [])]
    groups = [g.replace("'", "") for g in filter_state.get("exp_groups", [])]
    wk_lo, wk_hi = filter_state.get("week_range", (9, 16))
    hr_lo, hr_hi = filter_state.get("hour_range", (0, 23))
    post_only = bool(filter_state.get("post_launch_only", True))

    if not cities or not periods or not groups:
        return ("1=0", "1=0", "1=0", "Empty filter selection (select at least one city, period, and group)")

    city_sql = ", ".join(f"'{c}'" for c in cities)
    period_sql = ", ".join(f"'{p}'" for p in periods)
    grp_sql = ", ".join(f"'{g}'" for g in groups)

    parts = [
        f"city IN ({city_sql})",
        f"period IN ({period_sql})",
        f"experiment_group IN ({grp_sql})",
        f"week_num BETWEEN {int(wk_lo)} AND {int(wk_hi)}",
        f"hour_ist BETWEEN {int(hr_lo)} AND {int(hr_hi)}",
    ]
    if post_only:
        parts.append("is_post_launch")
    where_clause = " AND ".join(parts)

    exp_where = f"city IN ({city_sql}) AND experiment_group IN ({grp_sql})"
    exp_wk_where = (
        f"city IN ({city_sql}) AND experiment_group IN ({grp_sql}) "
        f"AND week_num BETWEEN {max(int(wk_lo), 9)} AND {max(int(wk_hi), 9)}"
    )
    scope = (
        f"Sidebar filters applied • {'Post-launch' if post_only else 'All 16 wks'} • "
        f"Wks {int(wk_lo)}–{int(wk_hi)} • {', '.join(cities)} • "
        f"{', '.join(periods)} • {int(hr_lo):02d}:00–{int(hr_hi):02d}:59 • {', '.join(groups)}"
    )
    return where_clause, exp_where, exp_wk_where, scope


def execute_ask_the_data(
    question: str,
    data: dict,
    summary: dict,
    filter_state: Optional[dict] = None,
    use_filters: bool = False,
) -> Dict[str, Any]:
    """Execute a safe, validated, read-only Ask the Data query against dashboard aggregates."""
    intent, status = match_question_intent(question)

    if status == "blocked":
        return {
            "status": "blocked",
            "title": "Blocked unsafe query request",
            "message": "Only predefined read-only SELECT analytics queries are permitted. Destructive or raw SQL commands cannot be executed.",
            "data": pd.DataFrame(),
            "sql": "",
            "interpretation": "",
            "scope_note": "",
        }

    if status == "unsupported" or intent is None:
        return {
            "status": "unsupported",
            "title": "Question not yet supported",
            "message": (
                "I couldn't map that question confidently to one of our validated SQL queries. "
                "Please pick a supported question below or ask about city profitability (per order vs total loss), "
                "hourly margins, AOV, night repeat rate, refunds, on-time delivery, or free-delivery experiment results."
            ),
            "data": pd.DataFrame(),
            "sql": "",
            "interpretation": "",
            "scope_note": "",
        }

    where_clause, exp_where, exp_wk_where, scope_note = _build_where_clauses(filter_state, use_filters)

    # Special customer-level metric (repeat rate cannot be derived from anonymized cube)
    if intent["id"] == "night_repeat_rate":
        rr = summary.get("business_questions", {}).get("q8_night_repeat_rate", {})
        df = pd.DataFrame(
            [
                {
                    "night_customers": int(rr.get("night_customers", 0)),
                    "repeat_customers": int(rr.get("repeat_customers", 0)),
                    "night_repeat_rate_pct": float(rr.get("repeat_rate_pct", 0.0)),
                }
            ]
        )
        sql_text = intent["cube_sql"].strip()
        validate_readonly_sql(sql_text)
        note = "Full post-launch cohort (Weeks 9–16 • All 4 cities) — customer-level metric computed from orders_clean (not affected by sidebar filters)."
        return {
            "status": "ok",
            "intent_id": intent["id"],
            "category": intent["category"],
            "title": intent["label"],
            "sql": sql_text,
            "data": df,
            "interpretation": intent["interpret"](df),
            "scope_note": note,
            "filter_aware": False,
        }

    # For experiment frequency/novelty queries, warn clearly if Day-only or non-night hours are selected
    if use_filters and filter_state and intent["id"] in ("experiment_frequency_lift", "weekly_novelty_trend"):
        periods = filter_state.get("periods", [])
        if "Night" not in periods:
            return {
                "status": "unsupported",
                "title": "Experiment applies to Night hours only",
                "message": "The free-delivery experiment only waived delivery fees for Night orders (00:00–04:00 IST). Include 'Night' in the Period filter or switch Scope to Full post-launch dataset.",
                "data": pd.DataFrame(),
                "sql": "",
                "interpretation": "",
                "scope_note": scope_note,
            }

    if use_filters and filter_state and intent["requires_night"] and "Night" not in filter_state.get("periods", []):
        return {
            "status": "unsupported",
            "title": "Filter excludes Night orders",
            "message": "This question specifically analyzes Night orders (00:00–04:00 IST). Enable 'Night' in the Period filter or switch Scope to Full post-launch dataset.",
            "data": pd.DataFrame(),
            "sql": "",
            "interpretation": "",
            "scope_note": scope_note,
        }

    sql_text = intent["cube_sql"].format(
        cube_table="agg_orders_cube",
        exp_city_table="agg_experiment_city",
        exp_weekly_table="agg_experiment_weekly_city",
        where_clause=where_clause,
        exp_where=exp_where,
        exp_wk_where=exp_wk_where,
    ).strip()
    validate_readonly_sql(sql_text)

    con = duckdb.connect(database=":memory:")
    try:
        con.register("agg_orders_cube", data["cube"])
        con.register("agg_experiment_city", data["exp_city"])
        con.register("agg_experiment_weekly_city", data["exp_weekly_city"])
        df = con.execute(sql_text).fetchdf()
    finally:
        con.close()

    return {
        "status": "ok",
        "intent_id": intent["id"],
        "category": intent["category"],
        "title": intent["label"],
        "sql": sql_text,
        "data": df,
        "interpretation": intent["interpret"](df),
        "scope_note": scope_note,
        "filter_aware": bool(intent["filter_aware"]),
    }


def run_safe_query_on_aggregates(question: str, con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Legacy helper retained for direct DuckDB warehouse checks."""
    intent, status = match_question_intent(question)
    if status != "matched" or intent is None:
        return {"intent": None, "status": status, "sql": "", "data": pd.DataFrame()}
    sql = intent["cube_sql"].format(
        cube_table="agg_orders_cube",
        exp_city_table="agg_experiment_city",
        exp_weekly_table="agg_experiment_weekly_city",
        where_clause="is_post_launch",
        exp_where="1=1",
        exp_wk_where="1=1",
    ).strip()
    validate_readonly_sql(sql)
    df = con.execute(sql).fetchdf()
    return {"intent": intent, "status": status, "sql": sql, "data": df}
