"""Human-in-the-loop approval service."""

from __future__ import annotations

from .storage import RelayStore


def approve_workflow(store: RelayStore, workflow_id: str, reviewer: str, comment: str = "") -> str:
    wf = store.get_workflow(workflow_id)
    if not wf:
        raise ValueError(f"Workflow not found: {workflow_id}")
    if wf["status"] == "BLOCKED":
        raise ValueError(f"Workflow '{workflow_id}' is policy-blocked and cannot be approved.")
    store.record_approval(workflow_id, "APPROVED", reviewer=reviewer, comment=comment)
    store.update_workflow_status(workflow_id, "APPROVED")
    return "APPROVED"


def reject_workflow(store: RelayStore, workflow_id: str, reviewer: str, comment: str = "") -> str:
    wf = store.get_workflow(workflow_id)
    if not wf:
        raise ValueError(f"Workflow not found: {workflow_id}")
    store.record_approval(workflow_id, "REJECTED", reviewer=reviewer, comment=comment)
    store.update_workflow_status(workflow_id, "REJECTED")
    return "REJECTED"
