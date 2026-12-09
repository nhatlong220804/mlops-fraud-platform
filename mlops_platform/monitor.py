"""Drift and canary checks: the two decisions an on-call person actually makes.

Both return a verdict and a reason string, so the caller never has to interpret a
bare boolean.
"""

from __future__ import annotations

import numpy as np

PSI_WATCH = 0.1
PSI_DRIFT = 0.25


def psi(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    """Population stability index with edges taken from the reference window."""
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if edges.size < 3:
        return 0.0

    reference_share = np.clip(
        np.histogram(reference, bins=edges)[0] / reference.size, 1e-6, None
    )
    current_share = np.clip(
        np.histogram(current, bins=edges)[0] / current.size, 1e-6, None
    )
    return float(
        np.sum((current_share - reference_share) * np.log(current_share / reference_share))
    )


def drift_verdict(value: float) -> str:
    if value >= PSI_DRIFT:
        return "drift"
    if value >= PSI_WATCH:
        return "watch"
    return "stable"


def should_rollback(
    canary: dict,
    production: dict,
    max_error_rate: float = 0.01,
    max_p95_ms: float = 200.0,
    min_recall: float = 0.40,
) -> tuple[bool, str]:
    """Roll back on a broken canary, not on a slightly worse metric.

    A canary exists to catch breakage; a small metric dip is the release gate's job.
    """
    reasons = []

    error_rate = canary.get("error_rate")
    if error_rate is None:
        return True, "canary error_rate missing"
    if error_rate > max_error_rate:
        reasons.append(f"error rate {error_rate:.2%} above {max_error_rate:.2%}")

    p95 = canary.get("p95_ms")
    if p95 is None:
        return True, "canary p95_ms missing"
    if p95 > max_p95_ms:
        reasons.append(f"p95 {p95:.0f} ms above {max_p95_ms:.0f} ms")

    recall = canary.get("recall_at_1pct_fpr")
    if recall is not None and recall < min_recall:
        reasons.append(f"recall {recall:.4f} below {min_recall:.2f}")

    production_recall = production.get("recall_at_1pct_fpr")
    if recall is not None and production_recall is not None:
        if recall < production_recall - 0.05:
            reasons.append(f"recall dropped {recall - production_recall:+.4f} vs production")

    if reasons:
        return True, "; ".join(reasons)
    return False, "canary healthy"
