# ADR 001 — Registry, gate, and the training boundary

| Field | Value |
|---|---|
| Status | accepted |
| Date | 2026-12-09 |
| Related | `docs/design/001-release-pipeline.md` (planned), `docs/slo.md` |

## Context

The fraud model has to be releasable without a human eyeballing a notebook. Three
boundaries were open:

1. Where does training live: the platform or the model repo?
2. What decides promotion?
3. How is a bad release undone?

## Options

| Option | How | Why not chosen |
|---|---|---|
| A. Platform owns training code | copy the training script into `platform/` | two copies drift; the model repo's tests stop covering what ships |
| B. Platform calls the model repo | run its training entrypoint, read the artefact | **chosen**: one implementation, and the interface is an artefact, not a function |
| C. Manual promotion only | a person reads the metrics and promotes | fine for a demo, useless as a gate; the interesting part is the rule |
| D. Automatic promotion on any green run | promote whenever training succeeds | measured failure mode in every real system: a slightly worse model replaces a good one |

## Decision

- Training stays in the model repo; the platform runs `scripts/train_artifact.py` as a
  subprocess and reads `models/artifact.json`.
- Promotion requires **both** `pr_auc` and `recall_at_1pct_fpr` to stay within 0.01 of
  production. Missing metrics reject the candidate.
- Rollback restores the most recent archived version and records both the archive and the
  promotion in an append-only event log.
- The gate's tolerance is deliberate: retrains are often triggered by drift, not by a
  metric chase.

## Consequences

- Positive: the platform has one interface to the model (an artefact), and the decision is
  reproducible from the registry.
- Negative: no manual approval step, which the design doc asked for. A bad candidate that
  clears the tolerance still ships.
- Negative: comparing point estimates rather than confidence intervals. With 3,104 test
  frauds the interval is narrow enough that this is defensible, but it is weaker than the
  CI-based gate used inside the model repo.

## Revisit trigger

Reopen when either is true:

1. A rejected-then-shipped candidate is observed in practice (tolerance too loose).
2. A human approval step is required by policy — then the gate becomes an input to
   approval rather than the decision.
