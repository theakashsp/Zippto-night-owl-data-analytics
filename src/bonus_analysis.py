"""Bonus analyses for Zippto Night Owl:
  - Bonus A: Do night users order more during the day? (with selection bias notes)
  - Bonus B: 4-week night demand forecast with time-based validation split
  - Bonus C: Safe 'Ask the Data' predefined read-only SQL query router
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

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

    # Difference-in-differences check: (Post day - Pre baseline)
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

    # Also test using the randomized instrument (free_delivery vs control) for daytime orders!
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
    """4-week daily night order forecast using linear trend + day-of-week seasonality (OLS).

    Why OLS Trend + Day-of-Week Dummies:
      - We have 56 post-launch nights (8 full weeks) — ideal for capturing trend
        and weekly seasonality without overfitting complex neural/SARIMAX models.
      - Easily interpretable by business stakeholders and evaluated cleanly on a
        chronological 42-day train / 14-day holdout validation split.
    """
    daily = con.execute(
        """
        SELECT
            order_date_ist AS ds,
            COUNT(*) AS y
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
        # Intercept + linear trend + 6 day-of-week dummies (Monday = reference 0)
        dummies = np.zeros((len(t_vals), 6), dtype=float)
        for d in range(1, 7):
            dummies[:, d - 1] = (dow_vals == d).astype(float)
        return np.column_stack([np.ones(len(t_vals)), t_vals, dummies])

    # Time-based validation split: first 42 days (6 weeks) train, last 14 days (2 weeks) test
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

    # Naive baseline (same weekday last week) for honest benchmarking
    y_naive = daily.iloc[split_idx - 7 : split_idx + 7]["y"].to_numpy(dtype=float)
    naive_mae = float(np.mean(np.abs(y_val - y_naive)))

    # Refit on all 56 days to forecast the next 28 days (4 weeks)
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

    # Prediction interval width incorporating parameter uncertainty: s * sqrt(1 + x'(X'X)^-1 x)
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


ASK_THE_DATA_INTENTS: list[Dict[str, Any]] = [
    {
        "id": "worst_night_city",
        "label": "Which city loses the most money at night?",
        "keywords": ["city", "lose", "loses", "losing", "worst", "negative", "margin"],
        "description": "Ranks all 4 cities by night contribution margin per order (post-launch).",
        "sql": """
            WITH city_store AS (
                SELECT city, SUM(night_store_fixed_cost) AS store_cost
                FROM night_store_spine GROUP BY city
            )
            SELECT
                o.city,
                COUNT(*) AS night_orders,
                ROUND((SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - cs.store_cost) / COUNT(*), 2) AS cm_per_night_order_inr,
                ROUND(SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - cs.store_cost, 2) AS total_night_cm_inr
            FROM orders_clean o
            JOIN city_store cs ON o.city = cs.city
            WHERE o.is_post_launch AND o.is_night
            GROUP BY o.city, cs.store_cost
            ORDER BY cm_per_night_order_inr ASC
        """,
    },
    {
        "id": "best_hour",
        "label": "Which hour has the highest contribution margin?",
        "keywords": ["hour", "highest", "best", "profitable", "margin", "time"],
        "description": "Shows contribution margin per order across operating hours (ranked highest first).",
        "sql": """
            SELECT
                hour_ist,
                period,
                COUNT(*) AS orders,
                ROUND(AVG(gmv), 2) AS aov_inr,
                ROUND(AVG(contribution_margin), 2) AS cm_per_order_inr,
                ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
            FROM orders_clean
            WHERE is_post_launch
            GROUP BY hour_ist, period
            ORDER BY cm_per_order_inr DESC
        """,
    },
    {
        "id": "aov_night_vs_day",
        "label": "How does night AOV compare with day AOV?",
        "keywords": ["aov", "average order", "compare", "basket", "night", "day"],
        "description": "Compares order volume, total GMV, AOV, and refund rate between Night and Day.",
        "sql": """
            SELECT
                period,
                COUNT(*) AS delivered_orders,
                ROUND(SUM(gmv) / COUNT(*), 2) AS aov_inr,
                ROUND(AVG(discount), 2) AS avg_discount_inr,
                ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee_inr,
                ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_pct
            FROM orders_clean
            WHERE is_post_launch
            GROUP BY period
            ORDER BY period DESC
        """,
    },
    {
        "id": "experiment_lift",
        "label": "Does free delivery increase night-order frequency?",
        "keywords": ["free delivery", "experiment", "lift", "frequency", "ab", "a/b", "control", "treatment"],
        "description": "Compares free_delivery vs control across all 42,000 assigned users.",
        "sql": """
            WITH user_night AS (
                SELECT e.customer_id, e.experiment_group, COALESCE(COUNT(o.order_id), 0) AS night_orders
                FROM dim_experiment e
                LEFT JOIN orders_clean o
                    ON e.customer_id = o.customer_id AND o.is_post_launch AND o.is_night
                GROUP BY 1, 2
            )
            SELECT
                experiment_group,
                COUNT(*) AS assigned_users,
                COUNT(*) FILTER (WHERE night_orders >= 1) AS converted_users,
                ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 1) / COUNT(*), 2) AS conversion_pct,
                SUM(night_orders) AS total_night_orders,
                ROUND(1.0 * SUM(night_orders) / COUNT(*), 4) AS night_orders_per_user
            FROM user_night
            GROUP BY experiment_group
            ORDER BY experiment_group DESC
        """,
    },
    {
        "id": "on_time_city",
        "label": "Which city has the best on-time delivery at night?",
        "keywords": ["on-time", "ontime", "sla", "fast", "delivery", "minutes", "late"],
        "description": "City-level SLA performance (delivered_minutes <= promised_minutes) at night.",
        "sql": """
            SELECT
                city,
                COUNT(*) AS night_orders,
                ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
                ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                ROUND(AVG(promised_minutes), 2) AS avg_promised_min
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY city
            ORDER BY on_time_pct DESC
        """,
    },
    {
        "id": "refund_comparison",
        "label": "How do refund rates compare by city and period?",
        "keywords": ["refund", "refunded", "return"],
        "description": "Refunded GMV as % of Gross GMV across cities and night/day periods.",
        "sql": """
            SELECT
                city,
                period,
                COUNT(*) AS orders,
                COUNT(*) FILTER (WHERE is_refunded) AS refunded_orders,
                ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
                ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_gmv_pct
            FROM orders_clean
            WHERE is_post_launch
            GROUP BY city, period
            ORDER BY refund_rate_gmv_pct DESC
        """,
    },
]


def match_question_intent(question: str) -> Tuple[Dict[str, Any], str]:
    """Match a natural-language question to a safe predefined read-only SQL template."""
    q_low = question.strip().lower()
    best_intent = ASK_THE_DATA_INTENTS[0]
    best_score = -1
    for intent in ASK_THE_DATA_INTENTS:
        score = sum(1 for kw in intent["keywords"] if kw in q_low)
        if score > best_score:
            best_score = score
            best_intent = intent
    note = (
        f"Matched validated query: **{best_intent['label']}**"
        if best_score > 0
        else f"Closest validated query: **{best_intent['label']}** (try asking about city losses, best hour, AOV, refunds, SLA, or free delivery)"
    )
    return best_intent, note


def run_safe_query_on_aggregates(question: str, con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Execute a safe read-only predefined query (never runs arbitrary user SQL)."""
    intent, note = match_question_intent(question)
    sql = intent["sql"].strip()
    df = con.execute(sql).fetchdf()
    return {"intent": intent, "note": note, "sql": sql, "data": df}
