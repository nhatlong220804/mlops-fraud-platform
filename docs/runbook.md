# Runbook — release and retrain

## Promote a retrained model

```bash
python scripts/retrain.py
```

It runs the model repo's training entrypoint, registers the result as `staging`, compares
two metrics against production, and promotes or refuses. The decision and the numbers are
written to `reports/m1-retrain.md` and to the registry event log.

## Approval gate

Promotion can require a named approver:

```bash
python scripts/retrain.py --require-approval --approve "nhnl"
python scripts/retrain.py --require-approval            # registers, then waits
```

`PLATFORM_REQUIRE_APPROVAL=1` turns the requirement on by default. Without an approver the
candidate stays in `staging` and the run reports `awaiting-approval`; nothing is promoted
silently.

In CI, `retrain.yml` runs inside the `production` GitHub Environment, so the job waits for a
configured reviewer before it starts. Configure required reviewers in
**Settings → Environments → production**; the workflow cannot do that itself.

## Roll back

```bash
python -c "from mlops_platform.registry import Registry; print(Registry('data/registry.db').rollback())"
```

Rollback promotes the most recent archived version back to production and archives the
current one. Both actions land in the event log with a timestamp.

## Inspect state

```bash
python -c "from mlops_platform.registry import Registry; r=Registry('data/registry.db'); print(r.get(stage='production')); print(r.history()[-5:])"
```

## Dry run

```bash
python scripts/retrain.py --dry-run
```

Uses fixed candidate metrics instead of training. That is what CI runs: it proves the
registry, gate and approval path work without data or credentials.

## Symptoms

| Symptom | Likely cause | Action |
|---|---|---|
| `retrain.py` exits with "training failed" | model repo missing data or venv | run the model repo's `scripts/download_data.py` first |
| Gate rejects twice in a row | data drift with no new signal | inspect `reports/m4-drift.md`; consider a feature change, not another retrain |
| Outcome is `awaiting-approval` | approval enabled, no `--approve` | re-run with an approver, or let the CI environment reviewer in |
| Registry file missing | fresh clone | it is created on first use; production will be empty |
| Two promotions seconds apart | concurrent jobs | the registry has no lock; run retrains from one scheduler |

## Known gaps

- The registry is SQLite on one machine; a real deployment needs a shared store.
- The scheduled workflow runs a dry-run because a fresh runner has neither data nor the
  model repo. Wiring real training needs a data mount and credentials.
- The gate compares point estimates, not confidence intervals (ADR 001).
