"""Executable answers for all 12 mandatory business questions (DuckDB SQL)."""

from __future__ import annotations

from typing import Any, Dict

import duckdb
import pandas as pd


def compute_all_business_questions(con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Run SQL queries for all 12 business questions and return structured results."""
    q1 = int(con.execute("SELECT COUNT(*) FROM orders_clean").fetchone()[0])

    q2_df = con.execute(
        """
        SELECT
            RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
            city,
            COUNT(*) AS delivered_orders,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
            ROUND(SUM(net_gmv), 2) AS net_gmv_inr
        FROM orders_clean
        WHERE is_post_launch
        GROUP BY city
        ORDER BY net_gmv_inr DESC
        """
    ).fetchdf()

    q3_row = con.execute(
        """
        SELECT
            COUNT(*) FILTER (WHERE is_night) AS night_orders,
            COUNT(*) AS total_post_launch_orders,
            ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS night_order_share_pct
        FROM orders_clean
        WHERE is_post_launch
        """
    ).fetchone()

    q4_df = con.execute(
        """
        SELECT
            period,
            COUNT(*) AS delivered_orders,
            ROUND(SUM(gmv), 2) AS total_gmv_inr,
            ROUND(SUM(gmv) / COUNT(*), 2) AS aov_inr
        FROM orders_clean
        WHERE is_post_launch
        GROUP BY period
        ORDER BY period DESC
        """
    ).fetchdf()

    q5_df = con.execute(
        """
        SELECT
            period,
            COUNT(*) AS delivered_orders,
            COUNT(*) FILTER (WHERE is_on_time) AS on_time_orders,
            ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 2) AS on_time_pct,
            ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
        FROM orders_clean
        WHERE is_post_launch
        GROUP BY period
        ORDER BY period DESC
        """
    ).fetchdf()

    q6_df = con.execute(
        """
        WITH store_night_costs AS (
            SELECT SUM(night_store_fixed_cost) AS total_night_store_cost
            FROM night_store_spine
        )
        SELECT
            o.period,
            COUNT(*) AS delivered_orders,
            ROUND(SUM(o.net_revenue) / COUNT(*), 2) AS avg_net_revenue_inr,
            ROUND(SUM(o.rider_cost) / COUNT(*), 2) AS avg_rider_cost_inr,
            ROUND(SUM(o.packaging_cost) / COUNT(*), 2) AS avg_packaging_cost_inr,
            ROUND(CASE WHEN o.period = 'Night' THEN snc.total_night_store_cost / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost_inr,
            ROUND(
                (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost)
                 - CASE WHEN o.period = 'Night' THEN snc.total_night_store_cost ELSE 0.0 END) / COUNT(*),
                2
            ) AS cm_per_order_inr,
            ROUND(
                (SUM(o.net_revenue_pre_refund) - SUM(o.rider_cost) - SUM(o.packaging_cost)
                 - CASE WHEN o.period = 'Night' THEN snc.total_night_store_cost ELSE 0.0 END) / COUNT(*),
                2
            ) AS cm_per_order_pre_refund_inr
        FROM orders_clean o
        CROSS JOIN store_night_costs snc
        WHERE o.is_post_launch
        GROUP BY o.period, snc.total_night_store_cost
        ORDER BY o.period DESC
        """
    ).fetchdf()

    q7_df = con.execute(
        """
        WITH city_store_cost AS (
            SELECT city, SUM(night_store_fixed_cost) AS city_night_store_cost
            FROM night_store_spine
            GROUP BY city
        )
        SELECT
            o.city,
            COUNT(*) AS night_orders,
            ROUND(SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - csc.city_night_store_cost, 2) AS total_night_cm_inr,
            ROUND(
                (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - csc.city_night_store_cost) / COUNT(*),
                2
            ) AS cm_per_night_order_inr
        FROM orders_clean o
        JOIN city_store_cost csc ON o.city = csc.city
        WHERE o.is_post_launch AND o.is_night
        GROUP BY o.city, csc.city_night_store_cost
        ORDER BY cm_per_night_order_inr ASC
        """
    ).fetchdf()

    q8_row = con.execute(
        """
        WITH c AS (
            SELECT customer_id, COUNT(*) AS n
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS night_customers,
            COUNT(*) FILTER (WHERE n >= 2) AS repeat_customers,
            ROUND(100.0 * COUNT(*) FILTER (WHERE n >= 2) / COUNT(*), 2) AS repeat_rate_pct
        FROM c
        """
    ).fetchone()

    q9_df = con.execute(
        """
        SELECT
            period,
            COUNT(*) AS delivered_orders,
            COUNT(*) FILTER (WHERE is_refunded) AS refunded_orders,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(refunded_gmv), 2) AS refunded_gmv_inr,
            ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_gmv_pct,
            ROUND(100.0 * COUNT(*) FILTER (WHERE is_refunded) / COUNT(*), 2) AS refund_rate_order_pct
        FROM orders_clean
        WHERE is_post_launch
        GROUP BY period
        ORDER BY period DESC
        """
    ).fetchdf()

    q10 = int(con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders").fetchone()[0])
    q11 = int(con.execute("SELECT COUNT(*) FROM stg_orders WHERE is_utc_source").fetchone()[0])

    q12_df = con.execute(
        """
        WITH user_night AS (
            SELECT
                e.customer_id,
                e.experiment_group,
                COALESCE(COUNT(o.order_id), 0) AS night_orders
            FROM dim_experiment e
            LEFT JOIN orders_clean o
                ON e.customer_id = o.customer_id
               AND o.is_post_launch
               AND o.is_night
            GROUP BY e.customer_id, e.experiment_group
        ),
        summary AS (
            SELECT
                experiment_group,
                COUNT(*) AS assigned_users,
                COUNT(*) FILTER (WHERE night_orders >= 1) AS converted_users,
                SUM(night_orders) AS total_night_orders,
                1.0 * SUM(night_orders) / COUNT(*) AS night_orders_per_user,
                100.0 * COUNT(*) FILTER (WHERE night_orders >= 1) / COUNT(*) AS conversion_rate_pct
            FROM user_night
            GROUP BY experiment_group
        )
        SELECT
            s.*,
            ROUND(
                100.0 * (
                    (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'free_delivery')
                    - (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'control')
                ) / (SELECT night_orders_per_user FROM summary WHERE experiment_group = 'control'),
                2
            ) AS frequency_lift_pct
        FROM summary s
        ORDER BY experiment_group DESC
        """
    ).fetchdf()

    return {
        "q1_delivered_orders": q1,
        "q2_net_gmv_by_city": q2_df,
        "q3_night_share": {
            "night_orders": int(q3_row[0]),
            "total_orders": int(q3_row[1]),
            "night_share_pct": float(q3_row[2]),
        },
        "q4_aov": q4_df,
        "q5_on_time": q5_df,
        "q6_cm_per_order": q6_df,
        "q7_city_night_cm": q7_df,
        "q8_night_repeat_rate": {
            "night_customers": int(q8_row[0]),
            "repeat_customers": int(q8_row[1]),
            "repeat_rate_pct": float(q8_row[2]),
        },
        "q9_refund_rate": q9_df,
        "q10_duplicates_removed": q10,
        "q11_utc_raw_rows": q11,
        "q12_experiment": q12_df,
    }


def compute_repeat_rate(night_order_counts: pd.Series) -> float:
    """Calculate night repeat rate (%) among customers with >= 1 night order."""
    active = night_order_counts[night_order_counts >= 1]
    if len(active) == 0:
        return 0.0
    return float((active >= 2).mean() * 100.0)


def compute_lift_pct(treatment_rate: float, control_rate: float) -> float:
    """Calculate percentage lift: (treatment - control) / control * 100."""
    if control_rate == 0:
        raise ValueError("Control rate cannot be zero when calculating percentage lift.")
    return float((treatment_rate - control_rate) / control_rate * 100.0)
