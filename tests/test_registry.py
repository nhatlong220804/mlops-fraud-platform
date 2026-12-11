"""Registry and gate: promotion needs a better number, rollback needs to work."""

import pytest

from mlops_platform.gate import decide
from mlops_platform.registry import Registry


def test_register_puts_a_model_in_staging(tmp_path):
    registry = Registry(tmp_path / "registry.db")

    model = registry.register("m1", {"pr_auc": 0.5}, {"git_sha": "abc"})

    assert model.stage == "staging"


def test_a_model_without_metrics_is_rejected(tmp_path):
    registry = Registry(tmp_path / "registry.db")

    with pytest.raises(ValueError, match="metrics"):
        registry.register("m1", {}, {"git_sha": "abc"})


def test_promoting_a_second_model_archives_the_first(tmp_path):
    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})
    registry.promote("m1")
    registry.register("m2", {"pr_auc": 0.6}, {})

    registry.promote("m2")

    assert registry.get(stage="production").version == "m2"
    assert registry.get("m1").stage == "archived"


def test_rollback_restores_the_archived_model(tmp_path):
    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})
    registry.promote("m1")
    registry.register("m2", {"pr_auc": 0.6}, {})
    registry.promote("m2")

    restored = registry.rollback()

    assert restored.version == "m1"
    assert registry.get(stage="production").version == "m1"


def test_rollback_without_history_fails_loudly(tmp_path):
    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})
    registry.promote("m1")

    with pytest.raises(LookupError):
        registry.rollback()


def test_history_records_every_action(tmp_path):
    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})
    registry.promote("m1")

    actions = [event["action"] for event in registry.history()]

    assert actions == ["register", "promote"]


def test_first_model_is_promoted_without_comparison():
    allowed, reason = decide({"pr_auc": 0.5, "recall_at_1pct_fpr": 0.4}, None)

    assert allowed is True
    assert "first release" in reason


def test_a_worse_candidate_is_rejected():
    allowed, reason = decide(
        {"pr_auc": 0.45, "recall_at_1pct_fpr": 0.40},
        {"pr_auc": 0.51, "recall_at_1pct_fpr": 0.43},
    )

    assert allowed is False
    assert "pr_auc dropped" in reason


def test_a_small_regression_within_tolerance_is_allowed():
    allowed, _ = decide(
        {"pr_auc": 0.505, "recall_at_1pct_fpr": 0.425},
        {"pr_auc": 0.51, "recall_at_1pct_fpr": 0.43},
        tolerance=0.01,
    )

    assert allowed is True


def test_a_candidate_missing_a_metric_is_rejected():
    allowed, reason = decide({"pr_auc": 0.9}, {"pr_auc": 0.5, "recall_at_1pct_fpr": 0.4})

    assert allowed is False
    assert "recall_at_1pct_fpr" in reason

def test_promotion_without_approval_is_refused_when_required(tmp_path):
    import pytest

    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})

    with pytest.raises(PermissionError, match="approver"):
        registry.promote("m1", require_approval=True)


def test_promotion_with_an_approver_records_the_name(tmp_path):
    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})

    registry.promote("m1", approved_by="nhnl", require_approval=True)

    event = [item for item in registry.history() if item["action"] == "promote"][-1]
    assert "nhnl" in event["detail"]


def test_approval_is_optional_by_default(tmp_path):
    registry = Registry(tmp_path / "registry.db")
    registry.register("m1", {"pr_auc": 0.5}, {})

    registry.promote("m1")

    assert registry.get(stage="production").version == "m1"
