"""Release service: current model, metrics, drift and canary verdicts.

This is the platform's own API, separate from the scoring API in the model repo.
It answers "what is in production" and "should this release be rolled back".
"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from mlops_platform.metrics import Metrics
from mlops_platform.monitor import drift_verdict, psi, should_rollback
from mlops_platform.registry import Registry

REGISTRY_PATH = Path(__file__).resolve().parents[1] / "data" / "registry.db"

app = FastAPI(title="mlops release service", version="0.2.0")
metrics = Metrics()


@app.middleware("http")
async def observe(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - started) * 1000
    metrics.observe(request.url.path, response.status_code, elapsed)
    return response


class DriftRequest(BaseModel):
    reference: list[float] = Field(min_length=10)
    current: list[float] = Field(min_length=10)


class DriftResponse(BaseModel):
    psi: float
    verdict: str


class CanaryRequest(BaseModel):
    error_rate: float = Field(ge=0, le=1)
    p95_ms: float = Field(gt=0)
    recall_at_1pct_fpr: float | None = None


class CanaryResponse(BaseModel):
    rollback: bool
    reason: str


@app.get("/health")
def health() -> dict:
    registry = Registry(REGISTRY_PATH)
    production = registry.get(stage="production")
    return {
        "status": "ok",
        "production": production.version if production else None,
        "metrics": production.metrics if production else None,
    }


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus() -> str:
    return metrics.render()


@app.post("/monitor/drift", response_model=DriftResponse)
def drift(request: DriftRequest) -> DriftResponse:
    value = psi(request.reference, request.current)
    return DriftResponse(psi=value, verdict=drift_verdict(value))


@app.post("/canary/verdict", response_model=CanaryResponse)
def canary(request: CanaryRequest) -> CanaryResponse:
    registry = Registry(REGISTRY_PATH)
    production = registry.get(stage="production")
    production_metrics = production.metrics if production else {}

    rollback, reason = should_rollback(
        {
            "error_rate": request.error_rate,
            "p95_ms": request.p95_ms,
            "recall_at_1pct_fpr": request.recall_at_1pct_fpr,
        },
        production_metrics,
    )
    return CanaryResponse(rollback=rollback, reason=reason)
