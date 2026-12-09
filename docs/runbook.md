# Runbook — release and retrain

## Promote a retrained model

```bash
python scripts/retrain.py
```

It runs the model repo's training entrypoint, registers the result as `staging`, compares
two metrics against production, and promotes or refuses. The decision and the numbers are
written to `reports/m1-retrain.md` and to the registry event log.

## Roll back

```bash
python -c "from platform.registry import Registry; print(Registry('data/registry.db').rollback())"
```

Rollback promotes the most recent archived version back to production and archives the
current one. Both actions land in the event log with a timestamp.

## Inspect state

```bash
python -c "from platform.registry import Registry; r=Registry('data/registry.db'); print(r.get(stage='production')); print(r.history()[-5:])"
```

## Symptoms

| Symptom | Likely cause | Action |
|---|---|---|
| `retrain.py` exits with "training failed" | model repo missing data or venv | run the model repo's `scripts/download_data.py` first |
| Gate rejects twice in a row | data drift with no new signal | inspect `reports/m4-drift.md`; consider a feature change, not another retrain |
| Registry file missing | fresh clone | it is created on first use; production will be empty |
| Two promotions seconds apart | concurrent jobs | the registry has no lock; run retrains from one scheduler |

## Known gaps

- The registry is SQLite on one machine; a real deployment needs a shared store.
- Nothing schedules `retrain.py`; the GitHub workflow exists but runs on a fresh runner with
  no data, so it is a placeholder until data is mounted.
- There is no approval step: promotion is automatic when the gate passes. The design doc
  asked for a manual gate before production, and that is not implemented.
