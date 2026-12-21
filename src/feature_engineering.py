"""Feature engineering helpers for customer-level and time-series analytics."""

from __future__ import annotations

import pandas as pd

from src.config import ANALYSIS_START_DATE, LAUNCH_TIMESTAMP_IST, NIGHT_END_HOUR, NIGHT_START_HOUR


def add_time_features(df: pd.DataFrame, ts_col: str = "created_at_ist") -> pd.DataFrame:
    """Derive calendar, week, hour, post-launch, and night/day features from IST timestamps."""
    out = df.copy()
    ts = pd.to_datetime(out[ts_col])
    launch = pd.Timestamp(LAUNCH_TIMESTAMP_IST)
    start = pd.Timestamp(ANALYSIS_START_DATE)

    out["order_date_ist"] = ts.dt.date
    out["hour_ist"] = ts.dt.hour
    out["day_of_week"] = ts.dt.day_name()
    out["is_weekend"] = ts.dt.dayofweek >= 5
    out["week_num"] = ((ts.dt.normalize() - start).dt.days // 7) + 1
    out["is_post_launch"] = ts >= launch
    out["is_night"] = (out["hour_ist"] >= NIGHT_START_HOUR) & (out["hour_ist"] < NIGHT_END_HOUR)
    out["period"] = out["is_night"].map({True: "Night", False: "Day"})
    return out


def build_customer_summary(orders_df: pd.DataFrame, experiment_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate post-launch night and day behavior to customer level across all assigned users."""
    post = orders_df[orders_df["is_post_launch"]].copy()
    pre = orders_df[~orders_df["is_post_launch"]].copy()

    night_agg = (
        post[post["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_discount=("discount", "sum"),
            night_refunded_gmv=("refunded_gmv", "sum"),
            night_cm=("contribution_margin", "sum"),
            night_on_time=("is_on_time", "sum"),
        )
    )

    day_agg = (
        post[~post["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_cm=("contribution_margin", "sum"),
        )
    )

    pre_agg = (
        pre.groupby("customer_id", as_index=False)
        .agg(
            pre_launch_orders=("order_id", "count"),
            pre_launch_gmv=("gmv", "sum"),
        )
    )

    cust = experiment_df[["customer_id", "experiment_group", "assigned_at"]].copy()
    cust = cust.merge(night_agg, on="customer_id", how="left")
    cust = cust.merge(day_agg, on="customer_id", how="left")
    cust = cust.merge(pre_agg, on="customer_id", how="left")

    num_cols = [c for c in cust.columns if c not in ("customer_id", "experiment_group", "assigned_at")]
    cust[num_cols] = cust[num_cols].fillna(0.0)
    cust["converted_night"] = (cust["night_orders"] >= 1).astype(int)
    cust["repeat_night"] = (cust["night_orders"] >= 2).astype(int)
    cust["has_night_order"] = cust["night_orders"] >= 1
    return cust
