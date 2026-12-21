"""Tests for unit economics and contribution margin calculations."""

from __future__ import annotations

import pytest

from src.unit_economics import compute_order_unit_economics


def test_margin_adjusted_refund_formula() -> None:
    # GMV=500, refund=100, discount=50, fee=25, rider=58, pkg=7, store=23
    # Net revenue = 0.22 * (500 - 100 - 50) + 25 = 0.22 * 350 + 25 = 77 + 25 = 102
    # Total cost = 58 + 7 + 23 = 88
    # CM = 102 - 88 = 14
    res = compute_order_unit_economics(
        gmv=500.0,
        discount=50.0,
        delivery_fee=25.0,
        rider_cost=58.0,
        refunded_gmv=100.0,
        allocated_night_store_cost=23.0,
        gross_margin_rate=0.22,
        packaging_cost=7.0,
        refund_treatment="margin_adjusted",
    )
    assert res["net_gmv"] == pytest.approx(400.0)
    assert res["net_revenue"] == pytest.approx(102.0)
    assert res["total_cost"] == pytest.approx(88.0)
    assert res["contribution_margin"] == pytest.approx(14.0)


def test_refund_sensitivity_modes() -> None:
    pre = compute_order_unit_economics(
        gmv=500.0, discount=0.0, delivery_fee=0.0, rider_cost=58.0, refunded_gmv=100.0,
        gross_margin_rate=0.22, packaging_cost=7.0, refund_treatment="pre_refund"
    )
    adj = compute_order_unit_economics(
        gmv=500.0, discount=0.0, delivery_fee=0.0, rider_cost=58.0, refunded_gmv=100.0,
        gross_margin_rate=0.22, packaging_cost=7.0, refund_treatment="margin_adjusted"
    )
    full = compute_order_unit_economics(
        gmv=500.0, discount=0.0, delivery_fee=0.0, rider_cost=58.0, refunded_gmv=100.0,
        gross_margin_rate=0.22, packaging_cost=7.0, refund_treatment="full_writeoff"
    )
    assert pre["contribution_margin"] > adj["contribution_margin"] > full["contribution_margin"]
    assert pre["net_revenue"] - adj["net_revenue"] == pytest.approx(22.0)
    assert pre["net_revenue"] - full["net_revenue"] == pytest.approx(100.0)
