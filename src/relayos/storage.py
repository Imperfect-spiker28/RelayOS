"""SQLite state persistence for workflows, steps, approvals, and audit events."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RelayStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    status TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    requires_approval INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_id TEXT NOT NULL,
                    step_order INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    connector TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    output_json TEXT,
                    error TEXT,
                    FOREIGN KEY (workflow_id) REFERENCES workflows(id)
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_id TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    reviewer TEXT NOT NULL,
                    comment TEXT,
                    decided_at TEXT NOT NULL,
                    FOREIGN KEY (workflow_id) REFERENCES workflows(id)
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.commit()

    def create_workflow(
        self,
        workflow_id: str,
        name: str,
        goal: str,
        status: str,
        risk_level: str,
        requires_approval: bool,
        steps: List[Dict[str, Any]],
    ) -> None:
        now = utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workflows (id, name, goal, status, risk_level, requires_approval, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (workflow_id, name, goal, status, risk_level, int(requires_approval), now, now),
            )
            for idx, step in enumerate(steps, start=1):
                conn.execute(
                    """
                    INSERT INTO steps (workflow_id, step_order, name, connector, action, payload_json, risk_level, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        workflow_id,
                        idx,
                        step["name"],
                        step["connector"],
                        step["action"],
                        json.dumps(step.get("payload", {})),
                        step["risk_level"],
                        "PENDING",
                    ),
                )
            conn.commit()
        self.log_event(workflow_id, "WORKFLOW_PLANNED", {"steps": len(steps), "risk_level": risk_level})

    def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM workflows WHERE id = ?", (workflow_id,)).fetchone()
            return dict(row) if row else None

    def get_steps(self, workflow_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM steps WHERE workflow_id = ? ORDER BY step_order ASC", (workflow_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def update_workflow_status(self, workflow_id: str, status: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE workflows SET status = ?, updated_at = ? WHERE id = ?",
                (status, utc_now(), workflow_id),
            )
            conn.commit()

    def update_step(
        self,
        step_id: int,
        status: str,
        attempts: int,
        output: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE steps
                SET status = ?, attempts = ?, output_json = ?, error = ?
                WHERE id = ?
                """,
                (status, attempts, json.dumps(output) if output is not None else None, error, step_id),
            )
            conn.commit()

    def record_approval(self, workflow_id: str, decision: str, reviewer: str, comment: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO approvals (workflow_id, decision, reviewer, comment, decided_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (workflow_id, decision, reviewer, comment, utc_now()),
            )
            conn.commit()
        self.log_event(workflow_id, f"APPROVAL_{decision}", {"reviewer": reviewer, "comment": comment})

    def get_latest_approval(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM approvals WHERE workflow_id = ? ORDER BY id DESC LIMIT 1",
                (workflow_id,),
            ).fetchone()
            return dict(row) if row else None

    def log_event(self, workflow_id: str, event_type: str, detail: Dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events (workflow_id, event_type, detail_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (workflow_id, event_type, json.dumps(detail), utc_now()),
            )
            conn.commit()

    def get_events(self, workflow_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE workflow_id = ? ORDER BY id ASC", (workflow_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def list_interrupted_workflows(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM workflows WHERE status IN ('RUNNING', 'FAILED') ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]
