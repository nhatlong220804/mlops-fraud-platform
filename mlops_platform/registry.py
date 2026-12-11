"""A tiny model registry: versions, stages, lineage, rollback.

SQLite on purpose. The interesting part is not the storage, it is that a model can
only reach production through a recorded decision.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS models (
    version TEXT PRIMARY KEY,
    stage TEXT NOT NULL,
    metrics TEXT NOT NULL,
    lineage TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT,
    at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class ModelVersion:
    version: str
    stage: str
    metrics: dict
    lineage: dict
    created_at: str


class Registry:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.executescript(SCHEMA)

    def _now(self) -> str:
        return datetime.now(UTC).isoformat(timespec="seconds")

    def register(self, version: str, metrics: dict, lineage: dict) -> ModelVersion:
        if not metrics:
            raise ValueError("metrics cannot be empty; a model without numbers is not registrable")
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO models VALUES (?, 'staging', ?, ?, ?)",
                (version, json.dumps(metrics), json.dumps(lineage), self._now()),
            )
            connection.execute(
                "INSERT INTO events (version, action, detail, at) VALUES (?, 'register', ?, ?)",
                (version, json.dumps(lineage), self._now()),
            )
        return self.get(version)

    def get(self, version: str | None = None, stage: str | None = None) -> ModelVersion | None:
        query = "SELECT version, stage, metrics, lineage, created_at FROM models"
        params: tuple = ()
        if version:
            query += " WHERE version = ?"
            params = (version,)
        elif stage:
            query += " WHERE stage = ? ORDER BY created_at DESC LIMIT 1"
            params = (stage,)
        else:
            query += " ORDER BY created_at DESC LIMIT 1"

        with sqlite3.connect(self.path) as connection:
            row = connection.execute(query, params).fetchone()
        if row is None:
            return None
        return ModelVersion(row[0], row[1], json.loads(row[2]), json.loads(row[3]), row[4])

    def promote(
        self,
        version: str,
        stage: str = "production",
        approved_by: str | None = None,
        require_approval: bool = False,
    ) -> None:
        """Promote a version. With `require_approval`, a named approver is mandatory."""
        if require_approval and not approved_by:
            raise PermissionError(
                "promotion requires an approver; pass approved_by or disable the requirement"
            )

        current = self.get(stage=stage)
        with sqlite3.connect(self.path) as connection:
            if current and current.version != version:
                connection.execute(
                    "UPDATE models SET stage = 'archived' WHERE version = ?", (current.version,)
                )
                connection.execute(
                    "INSERT INTO events (version, action, detail, at) VALUES (?, 'archive', ?, ?)",
                    (current.version, f"replaced by {version}", self._now()),
                )
            connection.execute("UPDATE models SET stage = ? WHERE version = ?", (stage, version))
            detail = f"{stage} by {approved_by}" if approved_by else stage
            connection.execute(
                "INSERT INTO events (version, action, detail, at) VALUES (?, 'promote', ?, ?)",
                (version, detail, self._now()),
            )

    def rollback(self, stage: str = "production") -> ModelVersion:
        """Demote the current model and bring back the most recent archived one."""
        current = self.get(stage=stage)
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT version FROM models WHERE stage = 'archived'"
                " ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            if row is None:
                raise LookupError("nothing to roll back to")
            previous = row[0]
            if current:
                connection.execute(
                    "UPDATE models SET stage = 'archived' WHERE version = ?", (current.version,)
                )
            connection.execute("UPDATE models SET stage = ? WHERE version = ?", (stage, previous))
            connection.execute(
                "INSERT INTO events (version, action, detail, at) VALUES (?, 'rollback', ?, ?)",
                (previous, f"replaced {current.version if current else 'none'}", self._now()),
            )
        return self.get(previous)

    def history(self) -> list[dict]:
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute(
                "SELECT version, action, detail, at FROM events ORDER BY id"
            ).fetchall()
        return [
            {"version": row[0], "action": row[1], "detail": row[2], "at": row[3]} for row in rows
        ]
