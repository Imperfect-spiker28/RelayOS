"""Deterministic workflow planner and risk classifier."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Dict, List

RISK_ORDER = {"low": 1, "medium": 2, "high": 3, "critical": 4}

_ACTION_RISK = {
    "github.create_issue": "medium",
    "github.comment_pr": "medium",
    "github.create_release": "high",
    "github.merge_pr": "high",
    "github.delete_repo": "critical",
    "telegram.send_message": "low",
    "shell.echo": "low",
}


@dataclass
class PlannedWorkflow:
    workflow_id: str
    name: str
    goal: str
    risk_level: str
    steps: List[Dict[str, Any]]


def classify_step_risk(connector: str, action: str, explicit_risk: str | None = None) -> str:
    if explicit_risk and explicit_risk.lower() in RISK_ORDER:
        return explicit_risk.lower()
    key = f"{connector}.{action}".lower()
    return _ACTION_RISK.get(key, "medium")


def build_plan(spec: Dict[str, Any]) -> PlannedWorkflow:
    name = str(spec.get("name") or "Untitled Workflow")
    goal = str(spec.get("goal") or name)
    raw_steps = spec.get("steps", [])
    if not isinstance(raw_steps, list) or not raw_steps:
        raise ValueError("Workflow spec must define a non-empty 'steps' array.")

    compiled: List[Dict[str, Any]] = []
    max_risk = "low"

    for idx, item in enumerate(raw_steps, start=1):
        connector = str(item.get("connector", "shell")).lower()
        action = str(item.get("action", "echo")).lower()
        risk = classify_step_risk(connector, action, item.get("risk_level"))
        if RISK_ORDER[risk] > RISK_ORDER[max_risk]:
            max_risk = risk
        compiled.append(
            {
                "name": str(item.get("name") or f"Step {idx}: {connector}.{action}"),
                "connector": connector,
                "action": action,
                "payload": dict(item.get("payload") or {}),
                "risk_level": risk,
            }
        )

    wf_id = str(spec.get("id") or f"wf-{uuid.uuid4().hex[:8]}")
    return PlannedWorkflow(workflow_id=wf_id, name=name, goal=goal, risk_level=max_risk, steps=compiled)
