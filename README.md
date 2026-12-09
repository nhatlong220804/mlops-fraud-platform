# MLOps Platform — Fraud Model Lifecycle

Canary deploys, automated rollback, drift monitoring and a retraining gate for the fraud model.

> Status: **skeleton** — implementation follows [`PLAN.md`](./PLAN.md).
> Metrics below are filled only when measured; no invented numbers.

## Problem

Make the fraud model's whole lifecycle reproducible and safe: build, register, deploy gradually, detect drift, retrain behind an evaluation gate, roll back fast.

## Quickstart

```bash
make setup
make lint
make test
```

## Layout

```
src/            # package code
tests/          # unit / integration / contract tests
docs/           # architecture, ADR, runbook, model card
reports/        # measured results (metrics, ablations, load tests)
.github/        # CI
```

## Metrics

| Metric | Result | Notes |
|---|---|---|
| _fill after measuring_ | — | — |

## Plan

See [`PLAN.md`](./PLAN.md) for the full 4-level depth checklist (core → rigor →
production → research) and the week-by-week execution.
