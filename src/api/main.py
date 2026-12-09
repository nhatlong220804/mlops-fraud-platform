"""Scoring API entrypoint. Implementation follows PLAN.md (week 10)."""

from fastapi import FastAPI

app = FastAPI(title="mlops-fraud-platform")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
