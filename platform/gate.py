"""Release gate: a candidate reaches production only if its numbers justify it."""

from __future__ import annotations


def decide(
    candidate: dict,
    production: dict | None,
    tolerance: float = 0.01,
    required: tuple[str, ...] = ("pr_auc", "recall_at_1pct_fpr"),
) -> tuple[bool, str]:
    """Promote when the candidate is not meaningfully worse on every required metric.

    `tolerance` allows a small regression, because a retrain is often run to fix drift
    rather than to chase a metric. Larger regressions are rejected.
    """
    missing = [metric for metric in required if metric not in candidate]
    if missing:
        return False, f"candidate metrics missing: {', '.join(missing)}"

    if production is None:
        return True, "no production model; first release"

    reasons = []
    for metric in required:
        if metric not in production:
            return False, f"production is missing {metric}; cannot compare"
        delta = candidate[metric] - production[metric]
        if delta < -tolerance:
            reasons.append(f"{metric} dropped {delta:+.4f}")
        else:
            reasons.append(f"{metric} {delta:+.4f}")

    if reasons and any("dropped" in reason for reason in reasons):
        return False, "; ".join(reasons)
    return True, "; ".join(reasons)
