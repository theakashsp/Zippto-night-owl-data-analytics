"""Reconciliation tests: verify SQL results match Python helpers & exported JSON."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.business_metrics import compute_lift_pct, compute_repeat_rate
from src.config import DUCKDB_PATH, SUMMARY_METRICS_JSON


def test_repeat_rate_and_lift_helpers() -> None:
    counts = pd.Series([0, 0, 1, 2, 3, 1])
    assert compute_repeat_rate(counts) == pytest.approx(50.0)
    assert compute_lift_pct(0.75, 0.60) == pytest.approx(25.0)
    with pytest.raises(ValueError):
        compute_lift_pct(1.0, 0.0)


@pytest.mark.skipif(not DUCKDB_PATH.exists() or not SUMMARY_METRICS_JSON.exists(), reason="Pipeline artifacts not built yet")
def test_sql_vs_summary_json_reconciliation() -> None:
    summary = json.loads(SUMMARY_METRICS_JSON.read_text(encoding="utf-8"))
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        # Q1 delivered orders reconciliation
        q1_sql = con.execute("SELECT COUNT(*) FROM orders_clean").fetchone()[0]
        assert q1_sql == summary["business_questions"]["q1_delivered_orders"]

        # Q10 duplicates reconciliation
        q10_sql = con.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders").fetchone()[0]
        assert q10_sql == summary["business_questions"]["q10_duplicates_removed"]

        # Q11 UTC rows reconciliation
        q11_sql = con.execute("SELECT COUNT(*) FROM stg_orders WHERE is_utc_source").fetchone()[0]
        assert q11_sql == summary["business_questions"]["q11_utc_raw_rows"]

        # Night store cost reconciliation (896 store-nights x 2300 = 2,060,800)
        spine_sum = float(con.execute("SELECT SUM(night_store_fixed_cost) FROM night_store_spine").fetchone()[0])
        alloc_sum = float(con.execute(
            "SELECT SUM(allocated_night_store_cost) FROM orders_clean WHERE is_post_launch AND is_night"
        ).fetchone()[0])
        assert spine_sum == pytest.approx(alloc_sum, abs=0.01)

        # Refund sum conservation
        r_clean = float(con.execute("SELECT SUM(refund_gmv_abs) FROM refunds_clean").fetchone()[0])
        r_orders = float(con.execute("SELECT SUM(refunded_gmv) FROM orders_clean").fetchone()[0])
        assert r_clean == pytest.approx(r_orders, abs=0.01)

        # Cube reconciliation against orders_clean
        cube = pd.read_parquet(Path(DUCKDB_PATH).parent / "agg_orders_cube.parquet")
        assert int(cube["orders"].sum()) == q1_sql
        net_gmv_sql = con.execute("SELECT SUM(net_gmv) FROM orders_clean").fetchone()[0]
        assert float(cube["net_gmv"].sum()) == pytest.approx(net_gmv_sql, abs=0.05)
    finally:
        con.close()
