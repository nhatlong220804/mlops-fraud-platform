
"""Release API: health, metrics, drift and canary endpoints."""

from fastapi.testclient import TestClient

from mlops_platform.metrics import Metrics
from src.api.main import app


def test_health_reports_the_api_is_up():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_metrics_are_exposed_in_prometheus_format():
    response = TestClient(app).get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "request_latency_ms_bucket" in response.text


def test_drift_endpoint_flags_a_shifted_distribution():
    reference = [float(i) for i in range(100)]
    current = [float(i) + 50 for i in range(100)]

    response = TestClient(app).post(
        "/monitor/drift", json={"reference": reference, "current": current}
    )

    assert response.status_code == 200
    assert response.json()["verdict"] in {"watch", "drift"}


def test_canary_endpoint_rolls_back_on_high_error_rate():
    response = TestClient(app).post(
        "/canary/verdict", json={"error_rate": 0.2, "p95_ms": 80}
    )

    assert response.status_code == 200
    assert response.json()["rollback"] is True


def test_canary_endpoint_keeps_a_healthy_release():
    response = TestClient(app).post(
        "/canary/verdict",
        json={"error_rate": 0.001, "p95_ms": 80, "recall_at_1pct_fpr": 0.43},
    )

    assert response.status_code == 200
    assert response.json()["rollback"] is False


def test_metrics_render_counts_each_observation():
    metrics = Metrics()
    metrics.observe("/score", 200, 12.0, decision="allow")
    metrics.observe("/score", 500, 300.0, decision="allow")

    text = metrics.render()

    assert "http_requests_total{path=\"/score\"} 2" in text
    assert "http_errors_total{path=\"/score\"} 1" in text
    assert "request_latency_ms_count 2" in text
