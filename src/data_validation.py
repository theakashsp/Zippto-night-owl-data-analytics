"""Automated validation checks for every stage of the data pipeline."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

import duckdb

from src.config import CANONICAL_CITIES

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    name: str
    passed: bool
    detail: str


def validate_cleaned_database(con: duckdb.DuckDBPyConnection) -> List[ValidationResult]:
    """Run strict data-quality & integrity assertions on the DuckDB database."""
    results: List[ValidationResult] = []

    def check(name: str, condition: bool, detail: str) -> None:
        results.append(ValidationResult(name=name, passed=bool(condition), detail=detail))
        if not condition:
            logger.error("VALIDATION FAILED: %s (%s)", name, detail)

    # 1. Primary key uniqueness
    total = con.execute("SELECT COUNT(*) FROM orders_clean").fetchone()[0]
    distinct_oids = con.execute("SELECT COUNT(DISTINCT order_id) FROM orders_clean").fetchone()[0]
    check("unique_order_id", total == distinct_oids, f"{total:,} rows vs {distinct_oids:,} unique order_ids")

    # 2. Only delivered, non-test rows in orders_clean
    bad_status = con.execute("SELECT COUNT(*) FROM orders_clean WHERE status <> 'DELIVERED'").fetchone()[0]
    check("delivered_only", bad_status == 0, f"non-delivered rows = {bad_status}")

    test_leak = con.execute("SELECT COUNT(*) FROM orders_clean WHERE customer_id LIKE '%TEST%'").fetchone()[0]
    check("no_test_orders", test_leak == 0, f"test rows leaked = {test_leak}")

    # 3. Canonical cities only
    cities = {r[0] for r in con.execute("SELECT DISTINCT city FROM orders_clean").fetchall()}
    check("canonical_cities", cities == set(CANONICAL_CITIES), f"found cities = {sorted(cities)}")

    # 4. Night/day classification rule (00:00 inclusive, 04:00 exclusive)
    bad_night = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean
        WHERE (is_night AND NOT (hour_ist >= 0 AND hour_ist < 4))
           OR (NOT is_night AND (hour_ist >= 0 AND hour_ist < 4))
        """
    ).fetchone()[0]
    check("night_day_classification", bad_night == 0, f"misclassified rows = {bad_night}")

    # 5. Zero pre-launch night orders
    pre_night = con.execute("SELECT COUNT(*) FROM orders_clean WHERE NOT is_post_launch AND is_night").fetchone()[0]
    check("no_pre_launch_night_orders", pre_night == 0, f"pre-launch night orders = {pre_night}")

    # 6. Positive GMV and valid net_gmv
    neg_gmv = con.execute("SELECT COUNT(*) FROM orders_clean WHERE gmv <= 0").fetchone()[0]
    check("positive_gmv", neg_gmv == 0, f"rows with gmv <= 0: {neg_gmv}")

    neg_net_gmv = con.execute("SELECT COUNT(*) FROM orders_clean WHERE net_gmv < -0.01").fetchone()[0]
    check("non_negative_net_gmv", neg_net_gmv == 0, f"rows with net_gmv < 0: {neg_net_gmv}")

    # 7. Zero orphan refunds & refund count conservation
    orphan_ref = con.execute(
        """
        SELECT COUNT(*) FROM refunds_clean r
        LEFT JOIN orders_clean o ON r.parent_order_id = o.order_id
        WHERE o.order_id IS NULL
        """
    ).fetchone()[0]
    check("zero_orphan_refunds", orphan_ref == 0, f"orphan refunds = {orphan_ref}")

    ref_sum_clean = float(con.execute("SELECT ROUND(SUM(refund_gmv_abs), 2) FROM refunds_clean").fetchone()[0])
    ref_sum_joined = float(con.execute("SELECT ROUND(SUM(refunded_gmv), 2) FROM orders_clean").fetchone()[0])
    check(
        "refund_sum_conservation",
        abs(ref_sum_clean - ref_sum_joined) < 0.01,
        f"refunds_clean={ref_sum_clean:,.2f} vs orders_clean={ref_sum_joined:,.2f}",
    )

    # 8. Store-night spine completeness (16 stores x 56 nights = 896)
    spine_cnt = con.execute("SELECT COUNT(*) FROM night_store_spine").fetchone()[0]
    spine_cost = float(con.execute("SELECT SUM(night_store_fixed_cost) FROM night_store_spine").fetchone()[0])
    alloc_cost = float(con.execute("SELECT SUM(allocated_night_store_cost) FROM orders_clean WHERE is_post_launch AND is_night").fetchone()[0])
    check("store_night_spine_complete", spine_cnt == 896, f"store-nights = {spine_cnt} (expected 896)")
    check(
        "night_store_cost_reconciliation",
        abs(spine_cost - alloc_cost) < 0.01,
        f"spine_cost={spine_cost:,.2f} vs allocated={alloc_cost:,.2f}",
    )

    # 9. Referential integrity
    bad_fk = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean o
        LEFT JOIN dim_customers c ON o.customer_id = c.customer_id
        LEFT JOIN dim_stores s ON o.store_id = s.store_id
        LEFT JOIN dim_riders r ON o.rider_id = r.rider_id
        LEFT JOIN dim_experiment e ON o.customer_id = e.customer_id
        WHERE c.customer_id IS NULL OR s.store_id IS NULL
           OR r.rider_id IS NULL OR e.customer_id IS NULL
        """
    ).fetchone()[0]
    check("referential_integrity", bad_fk == 0, f"missing FK rows = {bad_fk}")

    # 10. SLA flag integrity
    bad_sla = con.execute(
        """
        SELECT COUNT(*) FROM orders_clean
        WHERE delivered_minutes IS NULL
           OR (is_on_time AND delivered_minutes > promised_minutes)
           OR (NOT is_on_time AND delivered_minutes <= promised_minutes)
        """
    ).fetchone()[0]
    check("sla_flag_integrity", bad_sla == 0, f"bad SLA rows = {bad_sla}")

    return results
