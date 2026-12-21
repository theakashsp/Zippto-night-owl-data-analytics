"""Comprehensive tests for Ask the Data routing, security, filters, and reconciliation."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.bonus_analysis import (
    ASK_THE_DATA_INTENTS,
    execute_ask_the_data,
    match_question_intent,
    validate_readonly_sql,
)
from src.config import DUCKDB_PATH, PROCESSED_DATA_DIR, SUMMARY_METRICS_JSON


@pytest.fixture(scope="module")
def app_bundle():
    cube = pd.read_parquet(PROCESSED_DATA_DIR / "agg_orders_cube.parquet")
    cube["order_date_ist"] = pd.to_datetime(cube["order_date_ist"])
    data = {
        "cube": cube,
        "exp_city": pd.read_parquet(PROCESSED_DATA_DIR / "agg_experiment_city.parquet"),
        "exp_weekly_city": pd.read_parquet(PROCESSED_DATA_DIR / "agg_experiment_weekly_city.parquet"),
    }
    summary = json.loads(SUMMARY_METRICS_JSON.read_text(encoding="utf-8"))
    return data, summary


def test_validate_readonly_sql_blocks_destructive_and_multi_statements() -> None:
    validate_readonly_sql("SELECT 1")
    validate_readonly_sql("-- note\nWITH a AS (SELECT 1 AS x) SELECT * FROM a;")
    for bad in [
        "",
        "DROP TABLE orders_clean",
        "DELETE FROM orders_clean WHERE 1=1",
        "UPDATE orders_clean SET gmv = 0",
        "INSERT INTO orders_clean VALUES (1)",
        "SELECT 1; SELECT 2",
        "PRAGMA table_info('orders_clean')",
    ]:
        with pytest.raises(ValueError):
            validate_readonly_sql(bad)


def test_all_15_supported_questions_execute_and_interpret(app_bundle) -> None:
    data, summary = app_bundle
    assert len(ASK_THE_DATA_INTENTS) == 15
    for intent in ASK_THE_DATA_INTENTS:
        res = execute_ask_the_data(intent["label"], data=data, summary=summary, use_filters=False)
        assert res["status"] == "ok", f"Failed intent: {intent['id']}"
        assert res["intent_id"] == intent["id"]
        assert not res["data"].empty, f"Empty result for {intent['id']}"
        assert res["sql"].strip() != ""
        assert res["interpretation"].strip() != ""
        validate_readonly_sql(res["sql"])


def test_unsupported_and_unsafe_inputs_never_silently_fallback(app_bundle) -> None:
    data, summary = app_bundle
    for q in ["", "What is the weather in Tokyo?", "Tell me a joke about cats", "Who won the cricket match?"]:
        res = execute_ask_the_data(q, data=data, summary=summary)
        assert res["status"] == "unsupported", f"Should be unsupported: {q!r}"
        assert res["data"].empty
        assert res["sql"] == ""

    for q in ["DROP TABLE orders_clean", "DELETE FROM orders;--", "INSERT INTO users VALUES (1)"]:
        res = execute_ask_the_data(q, data=data, summary=summary)
        assert res["status"] == "blocked", f"Should be blocked: {q!r}"
        assert res["data"].empty
        assert res["sql"] == ""


def test_paraphrase_routing_avoids_keyword_collisions() -> None:
    cases = [
        ("Which city has the best on-time delivery at night?", "delivery_sla_by_city"),
        ("Which city loses the most total money at night?", "worst_night_city_total_loss"),
        ("Which city has the worst margin per night order?", "worst_night_city_per_order"),
        ("What percentage of night customers come back for 2 or more orders?", "night_repeat_rate"),
        ("Is the novelty effect decaying over time?", "weekly_novelty_trend"),
        ("How does paid fee vs free delivery affect city margin?", "experiment_profitability_by_city"),
    ]
    for q, expected_id in cases:
        intent, status = match_question_intent(q)
        assert status == "matched", f"Did not match: {q}"
        assert intent["id"] == expected_id, f"Expected {expected_id}, got {intent['id']} for {q}"


def test_city_ranking_distinguishes_per_order_vs_total_loss(app_bundle) -> None:
    data, summary = app_bundle
    per_ord = execute_ask_the_data(
        "Which city has the worst night contribution margin per order?", data=data, summary=summary
    )["data"]
    total = execute_ask_the_data(
        "Which city has the largest total night contribution loss?", data=data, summary=summary
    )["data"]

    # Worst per order = Hyderabad (-54.67)
    assert per_ord.iloc[0]["city"] == "Hyderabad"
    assert per_ord.iloc[0]["cm_per_night_order_inr"] == pytest.approx(-54.67, abs=0.01)
    assert int(per_ord.iloc[0]["rank_worst_per_order"]) == 1
    assert int(per_ord.iloc[0]["rank_worst_total_loss"]) == 2

    # Largest total loss = Gurugram (-280,221.90)
    assert total.iloc[0]["city"] == "Gurugram"
    assert total.iloc[0]["total_night_cm_inr"] == pytest.approx(-280221.90, abs=0.05)
    assert int(total.iloc[0]["rank_worst_total_loss"]) == 1
    assert int(total.iloc[0]["rank_worst_per_order"]) == 2


def test_hyderabad_exact_reconciliation_with_duckdb(app_bundle) -> None:
    data, summary = app_bundle
    res = execute_ask_the_data(
        "Which city has the worst night contribution margin per order?", data=data, summary=summary
    )["data"]
    hyd_ask = float(res[res["city"] == "Hyderabad"]["cm_per_night_order_inr"].iloc[0])
    hyd_json = float(
        [r for r in summary["business_questions"]["q7_city_night_cm"] if r["city"] == "Hyderabad"][0][
            "cm_per_night_order_inr"
        ]
    )
    assert hyd_ask == -54.67
    assert hyd_json == -54.67

    if DUCKDB_PATH.exists():
        con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
        try:
            hyd_sql = float(
                con.execute(
                    """
                    WITH cs AS (SELECT SUM(night_store_fixed_cost) AS sc FROM night_store_spine WHERE city = 'Hyderabad')
                    SELECT ROUND((SUM(net_revenue) - SUM(rider_cost) - SUM(packaging_cost) - (SELECT sc FROM cs)) / COUNT(*), 2)
                    FROM orders_clean WHERE is_post_launch AND is_night AND city = 'Hyderabad'
                    """
                ).fetchone()[0]
            )
            assert hyd_sql == -54.67
        finally:
            con.close()


def test_filter_consistency_and_day_only_guard(app_bundle) -> None:
    data, summary = app_bundle
    day_only = {
        "post_launch_only": True,
        "cities": ["Bengaluru", "Mumbai"],
        "week_range": (9, 16),
        "periods": ["Day"],
        "hour_range": (6, 23),
        "exp_groups": ["free_delivery", "control"],
    }
    res_blocked_night = execute_ask_the_data(
        "Which city has the worst night contribution margin per order?",
        data=data,
        summary=summary,
        filter_state=day_only,
        use_filters=True,
    )
    assert res_blocked_night["status"] == "unsupported"

    blr_mum = {
        "post_launch_only": True,
        "cities": ["Bengaluru", "Mumbai"],
        "week_range": (9, 12),
        "periods": ["Night", "Day"],
        "hour_range": (0, 23),
        "exp_groups": ["free_delivery", "control"],
    }
    res_filt = execute_ask_the_data(
        "How do Net GMV and overall profitability rank by city?",
        data=data,
        summary=summary,
        filter_state=blr_mum,
        use_filters=True,
    )
    assert res_filt["status"] == "ok"
    assert set(res_filt["data"]["city"].tolist()) == {"Bengaluru", "Mumbai"}

    # Reconcile filtered Ask-the-Data Net GMV directly against pandas cube
    cube = data["cube"]
    sub = cube[
        cube["is_post_launch"]
        & cube["city"].isin(["Bengaluru", "Mumbai"])
        & cube["week_num"].between(9, 12)
    ]
    expected_blr = float(sub[sub["city"] == "Bengaluru"]["net_gmv"].sum())
    actual_blr = float(res_filt["data"][res_filt["data"]["city"] == "Bengaluru"]["net_gmv_inr"].iloc[0])
    assert actual_blr == pytest.approx(expected_blr, abs=0.05)

    # Repeat rate transparently marks filter_aware=False
    res_rr = execute_ask_the_data(
        "What is the night repeat rate?",
        data=data,
        summary=summary,
        filter_state=blr_mum,
        use_filters=True,
    )
    assert res_rr["status"] == "ok"
    assert res_rr["filter_aware"] is False
    assert "not affected by sidebar filters" in res_rr["scope_note"]
