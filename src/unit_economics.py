"""Unit economics calculations matching cost_sheet.json and cost_rider_by_hour.csv."""

from __future__ import annotations

from typing import Dict

import duckdb
import pandas as pd

from src.config import load_cost_sheet


def compute_order_unit_economics(
    gmv: float,
    discount: float,
    delivery_fee: float,
    rider_cost: float,
    refunded_gmv: float = 0.0,
    allocated_night_store_cost: float = 0.0,
    gross_margin_rate: float | None = None,
    packaging_cost: float | None = None,
    refund_treatment: str = "margin_adjusted",
) -> Dict[str, float]:
    """Compute unit economics for a single order (pure-Python reference & test helper).

    Parameters
    ----------
    refund_treatment:
        - "margin_adjusted" (primary): 22% * (GMV - refunded_gmv - discount) + delivery_fee
        - "pre_refund": 22% * (GMV - discount) + delivery_fee
        - "full_writeoff": 22% * (GMV - discount) + delivery_fee - refunded_gmv
    """
    cs = load_cost_sheet()
    gm = float(cs["gross_margin_on_goods"] if gross_margin_rate is None else gross_margin_rate)
    pkg = float(cs["packaging_cost_per_order"] if packaging_cost is None else packaging_cost)

    if refund_treatment == "margin_adjusted":
        net_revenue = gm * (gmv - refunded_gmv - discount) + delivery_fee
    elif refund_treatment == "pre_refund":
        net_revenue = gm * (gmv - discount) + delivery_fee
    elif refund_treatment == "full_writeoff":
        net_revenue = gm * (gmv - discount) + delivery_fee - refunded_gmv
    else:
        raise ValueError(f"Unknown refund_treatment: {refund_treatment}")

    total_cost = rider_cost + pkg + allocated_night_store_cost
    cm = net_revenue - total_cost
    return {
        "net_gmv": gmv - refunded_gmv,
        "net_revenue": net_revenue,
        "rider_cost": rider_cost,
        "packaging_cost": pkg,
        "allocated_night_store_cost": allocated_night_store_cost,
        "total_cost": total_cost,
        "contribution_margin": cm,
    }


def get_unit_economics_tables(con: duckdb.DuckDBPyConnection) -> Dict[str, pd.DataFrame]:
    """Execute the core unit economics queries and return structured DataFrames."""
    night_day_pnl = con.execute(
        """
        WITH store_cost AS (
            SELECT SUM(night_store_fixed_cost) AS total_night_store_cost
            FROM night_store_spine
        )
        SELECT
            o.period,
            COUNT(*) AS orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(o.refunded_gmv), 2) AS refunded_gmv,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv,
            ROUND(SUM(o.discount), 2) AS total_discount,
            ROUND(SUM(o.delivery_fee), 2) AS total_delivery_fee,
            ROUND(SUM(o.net_revenue), 2) AS net_revenue,
            ROUND(SUM(o.rider_cost), 2) AS total_rider_cost,
            ROUND(SUM(o.packaging_cost), 2) AS total_packaging_cost,
            ROUND(CASE WHEN o.period = 'Night' THEN sc.total_night_store_cost ELSE 0.0 END, 2) AS total_night_store_cost,
            ROUND(
                SUM(o.rider_cost) + SUM(o.packaging_cost)
                + CASE WHEN o.period = 'Night' THEN sc.total_night_store_cost ELSE 0.0 END,
                2
            ) AS total_operating_cost,
            ROUND(
                SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost)
                - CASE WHEN o.period = 'Night' THEN sc.total_night_store_cost ELSE 0.0 END,
                2
            ) AS total_cm,
            ROUND(
                (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost)
                 - CASE WHEN o.period = 'Night' THEN sc.total_night_store_cost ELSE 0.0 END) / COUNT(*),
                2
            ) AS cm_per_order,
            ROUND(
                (SUM(o.net_revenue_pre_refund) - SUM(o.rider_cost) - SUM(o.packaging_cost)
                 - CASE WHEN o.period = 'Night' THEN sc.total_night_store_cost ELSE 0.0 END) / COUNT(*),
                2
            ) AS cm_per_order_pre_refund,
            ROUND(SUM(o.contribution_margin_full_refund_writeoff) / COUNT(*), 2) AS cm_per_order_full_writeoff
        FROM orders_clean o
        CROSS JOIN store_cost sc
        WHERE o.is_post_launch
        GROUP BY o.period, sc.total_night_store_cost
        ORDER BY o.period DESC
        """
    ).fetchdf()

    hourly = con.execute(
        """
        SELECT
            hour_ist,
            period,
            COUNT(*) AS orders,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(AVG(gmv), 2) AS aov,
            ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
            ROUND(AVG(discount), 2) AS avg_discount,
            ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
            ROUND(AVG(rider_cost), 2) AS avg_rider_cost,
            ROUND(AVG(packaging_cost), 2) AS avg_packaging_cost,
            ROUND(AVG(allocated_night_store_cost), 2) AS avg_night_store_cost,
            ROUND(AVG(contribution_margin), 2) AS cm_per_order,
            ROUND(SUM(contribution_margin), 2) AS total_cm,
            ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
            ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 2) AS refund_rate_pct
        FROM orders_clean
        WHERE is_post_launch
        GROUP BY hour_ist, period
        ORDER BY hour_ist
        """
    ).fetchdf()

    city_night = con.execute(
        """
        WITH city_spine AS (
            SELECT
                city,
                COUNT(*) AS store_nights,
                COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_store_nights,
                SUM(night_store_fixed_cost) AS total_night_store_cost,
                AVG(store_night_orders) AS avg_orders_per_store_night
            FROM night_store_spine
            GROUP BY city
        )
        SELECT
            o.city,
            COUNT(*) AS night_orders,
            cs.store_nights,
            cs.zero_order_store_nights,
            ROUND(cs.avg_orders_per_store_night, 2) AS avg_orders_per_store_night,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(o.net_gmv), 2) AS net_gmv,
            ROUND(SUM(o.discount), 2) AS total_discount,
            ROUND(SUM(o.delivery_fee), 2) AS total_delivery_fee,
            ROUND(SUM(o.net_revenue), 2) AS net_revenue,
            ROUND(SUM(o.rider_cost), 2) AS total_rider_cost,
            ROUND(SUM(o.packaging_cost), 2) AS total_packaging_cost,
            ROUND(cs.total_night_store_cost, 2) AS total_night_store_cost,
            ROUND(SUM(o.rider_cost) + SUM(o.packaging_cost) + cs.total_night_store_cost, 2) AS total_operating_cost,
            ROUND(SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - cs.total_night_store_cost, 2) AS total_night_cm,
            ROUND(
                (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost) - cs.total_night_store_cost) / COUNT(*),
                2
            ) AS cm_per_night_order,
            ROUND(100.0 * AVG(CASE WHEN o.is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
            ROUND(100.0 * SUM(o.refunded_gmv) / SUM(o.gmv), 2) AS refund_rate_pct
        FROM orders_clean o
        JOIN city_spine cs ON o.city = cs.city
        WHERE o.is_post_launch AND o.is_night
        GROUP BY o.city, cs.store_nights, cs.zero_order_store_nights, cs.total_night_store_cost, cs.avg_orders_per_store_night
        ORDER BY cm_per_night_order ASC
        """
    ).fetchdf()

    store_utilization = con.execute(
        """
        SELECT
            city,
            store_id,
            COUNT(*) AS total_nights,
            COUNT(*) FILTER (WHERE is_zero_order_store_night) AS zero_order_nights,
            SUM(store_night_orders) AS total_night_orders,
            MIN(store_night_orders) AS min_orders_per_night,
            ROUND(AVG(store_night_orders), 2) AS avg_orders_per_night,
            MAX(store_night_orders) AS max_orders_per_night,
            ROUND(SUM(night_store_fixed_cost), 2) AS total_fixed_cost,
            ROUND(SUM(night_store_fixed_cost) / NULLIF(SUM(store_night_orders), 0), 2) AS avg_fixed_cost_per_order
        FROM night_store_spine
        GROUP BY city, store_id
        ORDER BY avg_orders_per_night DESC
        """
    ).fetchdf()

    breakeven = con.execute(
        """
        WITH night_var AS (
            SELECT
                city,
                COUNT(*) AS night_orders,
                AVG(net_revenue - rider_cost - packaging_cost) AS var_cm_per_order
            FROM orders_clean
            WHERE is_post_launch AND is_night
            GROUP BY city
        ),
        spine AS (
            SELECT city, AVG(store_night_orders) AS avg_orders_per_store_night
            FROM night_store_spine
            GROUP BY city
        )
        SELECT
            nv.city,
            ROUND(nv.var_cm_per_order, 2) AS variable_cm_before_store_cost,
            ROUND(sp.avg_orders_per_store_night, 2) AS current_orders_per_store_night,
            CASE
                WHEN nv.var_cm_per_order > 0 THEN ROUND(2300.0 / nv.var_cm_per_order, 1)
                ELSE NULL
            END AS breakeven_orders_per_store_night
        FROM night_var nv
        JOIN spine sp ON nv.city = sp.city
        ORDER BY nv.city
        """
    ).fetchdf()

    return {
        "night_day_pnl": night_day_pnl,
        "hourly": hourly,
        "city_night": city_night,
        "store_utilization": store_utilization,
        "breakeven": breakeven,
    }
