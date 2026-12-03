"""Tests for RelayOS."""

from __future__ import annotations

import json
from pathlib import Path

from relayos.approvals import approve_workflow
from relayos.cli import main
from relayos.engine import plan_workflow, recover_workflows, run_workflow
from relayos.storage import RelayStore


def test_policy_blocks_protected_target_and_dangerous_action(tmp_path: Path) -> None:
    store = RelayStore(tmp_path / "relay.db")
    res = plan_workflow(
        store,
        {
            "id": "wf-blocked",
            "name": "Unsafe Op",
            "steps": [
                {
                    "name": "Delete repo",
                    "connector": "github",
                    "action": "delete_repo",
                    "payload": {"repo": "Imperfect-spiker28/Superhuman"},
                }
            ],
        },
    )
    assert res["status"] == "BLOCKED"
    exec_res = run_workflow(store, "wf-blocked", dry_run=True)
    assert exec_res.status == "BLOCKED"


def test_high_risk_workflow_requires_approval_then_executes(tmp_path: Path) -> None:
    store = RelayStore(tmp_path / "relay.db")
    plan = plan_workflow(
        store,
        {
            "id": "wf-release",
            "name": "Release Flow",
            "steps": [
                {"name": "Tag release", "connector": "github", "action": "create_release", "payload": {"tag": "v1.0"}},
                {"name": "Notify", "connector": "telegram", "action": "send_message", "payload": {"text": "done"}},
            ],
        },
    )
    assert plan["status"] == "PENDING_APPROVAL"

    paused = run_workflow(store, "wf-release", dry_run=True)
    assert paused.status == "PENDING_APPROVAL"

    approve_workflow(store, "wf-release", reviewer="anwin", comment="LGTM")
    done = run_workflow(store, "wf-release", dry_run=True)
    assert done.status == "COMPLETED"
    assert done.completed_steps == 2


def test_recovery_resumes_interrupted_workflow(tmp_path: Path) -> None:
    store = RelayStore(tmp_path / "relay.db")
    plan_workflow(
        store,
        {
            "id": "wf-recover",
            "name": "Recovery Test",
            "steps": [
                {"name": "Step 1", "connector": "shell", "action": "echo", "payload": {"message": "one"}},
                {"name": "Step 2", "connector": "shell", "action": "echo", "payload": {"message": "two"}},
            ],
        },
    )
    steps = store.get_steps("wf-recover")
    store.update_step(steps[0]["id"], "COMPLETED", attempts=1, output={"status": "ok"})
    store.update_workflow_status("wf-recover", "RUNNING")

    recovered = recover_workflows(store, dry_run=False)
    assert len(recovered) == 1
    assert recovered[0].status == "COMPLETED"
    assert recovered[0].completed_steps == 2


def test_cli_plan_approve_run_status_json(tmp_path: Path, capsys) -> None:
    db = tmp_path / "cli.db"
    spec = tmp_path / "spec.json"
    spec.write_text(
        json.dumps(
            {
                "id": "wf-cli",
                "name": "CLI Test",
                "steps": [
                    {"name": "Echo", "connector": "shell", "action": "echo", "payload": {"message": "hi"}}
                ],
            }
        ),
        encoding="utf-8",
    )

    assert main(["plan", str(spec), "--db", str(db), "--json"]) == 0
    capsys.readouterr()
    assert main(["run", "wf-cli", "--db", str(db), "--json"]) == 0
    run_out = json.loads(capsys.readouterr().out)
    assert run_out["status"] == "COMPLETED"

    assert main(["status", "wf-cli", "--db", str(db), "--json"]) == 0
    stat_out = json.loads(capsys.readouterr().out)
    assert stat_out["workflow"]["status"] == "COMPLETED"
    assert len(stat_out["events"]) >= 2
