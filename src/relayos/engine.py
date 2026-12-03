"""Workflow execution engine with policy gates, retries, and crash recovery."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List

from .connectors import execute_connector
from .planner import build_plan
from .policy import PolicyConfig, evaluate_policy
from .storage import RelayStore


@dataclass
class ExecutionResult:
    workflow_id: str
    status: str
    completed_steps: int
    total_steps: int
    message: str


def plan_workflow(store: RelayStore, spec: Dict[str, Any], policy_cfg: PolicyConfig | None = None) -> Dict[str, Any]:
    planned = build_plan(spec)
    decision = evaluate_policy(planned.steps, config=policy_cfg)

    if not decision.allowed:
        status = "BLOCKED"
    elif decision.requires_approval:
        status = "PENDING_APPROVAL"
    else:
        status = "READY"

    store.create_workflow(
        workflow_id=planned.workflow_id,
        name=planned.name,
        goal=planned.goal,
        status=status,
        risk_level=planned.risk_level,
        requires_approval=decision.requires_approval,
        steps=planned.steps,
    )
    return {
        "workflow_id": planned.workflow_id,
        "status": status,
        "risk_level": planned.risk_level,
        "requires_approval": decision.requires_approval,
        "reasons": decision.reasons,
    }


def run_workflow(
    store: RelayStore,
    workflow_id: str,
    dry_run: bool = False,
    max_retries: int = 1,
) -> ExecutionResult:
    wf = store.get_workflow(workflow_id)
    if not wf:
        raise ValueError(f"Workflow not found: {workflow_id}")

    steps = store.get_steps(workflow_id)
    if wf["status"] == "BLOCKED":
        return ExecutionResult(workflow_id, "BLOCKED", 0, len(steps), "Blocked by policy.")
    if wf["status"] == "REJECTED":
        return ExecutionResult(workflow_id, "REJECTED", 0, len(steps), "Rejected by reviewer.")
    if wf["requires_approval"] and wf["status"] == "PENDING_APPROVAL":
        return ExecutionResult(
            workflow_id, "PENDING_APPROVAL", 0, len(steps), "Human approval required before execution."
        )

    store.update_workflow_status(workflow_id, "RUNNING")
    store.log_event(workflow_id, "EXECUTION_STARTED", {"dry_run": dry_run})

    completed = sum(1 for s in steps if s["status"] == "COMPLETED")
    for step in steps:
        if step["status"] == "COMPLETED":
            continue
        payload = json.loads(step["payload_json"])
        attempts = int(step["attempts"])
        last_err: str | None = None
        succeeded = False

        for _ in range(max_retries + 1):
            attempts += 1
            try:
                output = execute_connector(step["connector"], step["action"], payload, dry_run=dry_run)
                store.update_step(step["id"], "COMPLETED", attempts, output=output, error=None)
                store.log_event(workflow_id, "STEP_COMPLETED", {"step": step["name"], "attempts": attempts})
                completed += 1
                succeeded = True
                break
            except Exception as exc:
                last_err = str(exc)
                store.update_step(step["id"], "FAILED", attempts, output=None, error=last_err)

        if not succeeded:
            store.update_workflow_status(workflow_id, "FAILED")
            store.log_event(workflow_id, "WORKFLOW_FAILED", {"step": step["name"], "error": last_err})
            return ExecutionResult(
                workflow_id,
                "FAILED",
                completed,
                len(steps),
                f"Step '{step['name']}' failed: {last_err}",
            )

    store.update_workflow_status(workflow_id, "COMPLETED")
    store.log_event(workflow_id, "WORKFLOW_COMPLETED", {"completed_steps": completed})
    return ExecutionResult(workflow_id, "COMPLETED", completed, len(steps), "All steps completed.")


def recover_workflows(store: RelayStore, dry_run: bool = False) -> List[ExecutionResult]:
    """Resume workflows left in RUNNING or FAILED state."""
    results: List[ExecutionResult] = []
    for wf in store.list_interrupted_workflows():
        store.log_event(wf["id"], "RECOVERY_TRIGGERED", {"previous_status": wf["status"]})
        results.append(run_workflow(store, wf["id"], dry_run=dry_run))
    return results
