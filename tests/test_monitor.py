
"""Drift verdicts and canary rollback rules."""

import numpy as np

from mlops_platform.monitor import drift_verdict, psi, should_rollback


def test_psi_is_near_zero_for_the_same_distribution():
    rng = np.random.default_rng(0)
    reference = rng.normal(size=2000)

    assert psi(reference, reference) < 0.01


def test_psi_grows_when_the_distribution_shifts():
    rng = np.random.default_rng(1)
    reference = rng.normal(0, 1, size=2000)
    shifted = rng.normal(2, 1, size=2000)

    assert psi(reference, shifted) > 0.25


def test_drift_verdict_thresholds():
    assert drift_verdict(0.05) == "stable"
    assert drift_verdict(0.15) == "watch"
    assert drift_verdict(0.40) == "drift"


def test_healthy_canary_is_kept():
    rollback, reason = should_rollback(
        {"error_rate": 0.001, "p95_ms": 90, "recall_at_1pct_fpr": 0.43},
        {"recall_at_1pct_fpr": 0.43},
    )

    assert rollback is False
    assert reason == "canary healthy"


def test_error_rate_above_budget_rolls_back():
    rollback, reason = should_rollback(
        {"error_rate": 0.05, "p95_ms": 90, "recall_at_1pct_fpr": 0.43}, {}
    )

    assert rollback is True
    assert "error rate" in reason


def test_latency_above_budget_rolls_back():
    rollback, reason = should_rollback(
        {"error_rate": 0.0, "p95_ms": 350, "recall_at_1pct_fpr": 0.43}, {}
    )

    assert rollback is True
    assert "p95" in reason


def test_missing_metrics_roll_back_instead_of_passing():
    rollback, reason = should_rollback({"p95_ms": 90}, {})

    assert rollback is True
    assert "error_rate" in reason


def test_a_large_recall_drop_rolls_back_but_a_small_one_does_not():
    small, _ = should_rollback(
        {"error_rate": 0.0, "p95_ms": 90, "recall_at_1pct_fpr": 0.42},
        {"recall_at_1pct_fpr": 0.43},
    )
    large, reason = should_rollback(
        {"error_rate": 0.0, "p95_ms": 90, "recall_at_1pct_fpr": 0.30},
        {"recall_at_1pct_fpr": 0.43},
    )

    assert small is False
    assert large is True
    assert "recall dropped" in reason
