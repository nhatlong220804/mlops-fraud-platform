# MLOps Platform — Fraud Model Lifecycle

[![ci](https://github.com/nhatlong220804/mlops-fraud-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/nhatlong220804/mlops-fraud-platform/actions/workflows/ci.yml)

Canary deploys, automated rollback, drift monitoring and a retraining gate for the fraud model.

> Status: **skeleton** - implementation follows [`PLAN.md`](./PLAN.md).
> Metrics are filled only when measured; no invented numbers.

## Problem

Make the fraud model's whole lifecycle reproducible and safe: build, register, deploy gradually, detect drift, retrain behind an evaluation gate, roll back fast.

## Design docs

This project is written **spec-first**. Start from
[`docs/design/000-template.md`](docs/design/000-template.md) and
[`docs/adr/000-template.md`](docs/adr/000-template.md); the first real design doc is due in
M1, and it gets a "Spec vs reality" section after measurement. Quality bar:
`projects/SPEC_TRACK.md`.

## Quickstart

With `make` (Linux/macOS/CI):

```bash
make setup && make lint && make test
```

On Windows without `make`:

```powershell
.\task.ps1 setup
.\task.ps1 lint
.\task.ps1 test
```

Local stack (after M1 of the plan):

```bash
docker compose up
```

## Layout

```
platform/       # registry, deploy, gate, drift
jobs/           # retrain, backfill
monitoring/     # prometheus, grafana, alerts
infra/          # terraform / bicep
docs/           # SLO, runbook, postmortem, model card
reports/        # measured results
```

## Metrics

| Metric | Target | Result |
|---|---|---|
| Lead time (commit to deploy) | <= 15 min | - |
| Rollback MTTR | <= 5 min | - |
| Error rate | < 0.5% | - |
| Cost / 1k predictions | reported | - |

## Plan

See [`PLAN.md`](./PLAN.md) for the full depth checklist (core, rigor, production, research) and the milestone-by-milestone execution.
