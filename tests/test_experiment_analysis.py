"""Tests for experiment statistical helpers."""

from __future__ import annotations

import numpy as np
import pytest

from src.experiment_analysis import (
    customer_bootstrap_diff,
    customer_cluster_ratio_bootstrap,
    two_proportion_z_test,
)


def test_two_proportion_z_test() -> None:
    res = two_proportion_z_test(x_treat=600, n_treat=1000, x_ctrl=500, n_ctrl=1000)
    assert res["treatment"] == pytest.approx(0.6)
    assert res["control"] == pytest.approx(0.5)
    assert res["abs_diff"] == pytest.approx(0.1)
    assert res["rel_lift_pct"] == pytest.approx(20.0)
    assert res["p_value"] < 0.001
    assert res["ci_low"] < res["abs_diff"] < res["ci_high"]


def test_customer_bootstrap_diff() -> None:
    rng = np.random.default_rng(1)
    t = rng.poisson(1.2, size=500).astype(float)
    c = rng.poisson(1.0, size=500).astype(float)
    res = customer_bootstrap_diff(t, c, n_boot=500, seed=42)
    assert res["abs_diff"] == pytest.approx(t.mean() - c.mean())
    assert res["ci_low"] <= res["abs_diff"] <= res["ci_high"]


def test_customer_cluster_ratio_bootstrap() -> None:
    tn = np.array([1000.0, 500.0, 1500.0, 800.0, 1200.0])
    td = np.array([2.0, 1.0, 3.0, 2.0, 2.0])
    cn = np.array([400.0, 900.0, 450.0, 850.0, 400.0])
    cd = np.array([1.0, 2.0, 1.0, 2.0, 1.0])
    res = customer_cluster_ratio_bootstrap(tn, td, cn, cd, n_boot=300, seed=42)
    assert res["treatment"] == pytest.approx(500.0)
    assert res["control"] == pytest.approx(3000.0 / 7.0)
    assert res["ci_low"] <= res["abs_diff"] <= res["ci_high"]
