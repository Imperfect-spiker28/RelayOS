"""Command-line interface for RelayOS."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .approvals import approve_workflow, reject_workflow
from .engine import plan_workflow, recover_workflows, run_workflow
from .storage import RelayStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="relayos",
        description="Policy-gated workflow orchestrator with approvals, SQLite state, and connectors.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Compile and store a workflow plan from a JSON spec")
    p_plan.add_argument("spec", help="Path to workflow JSON spec")
    p_plan.add_argument("--db", default="relayos.db", help="SQLite state file")
    p_plan.add_argument("--json", action="store_true", help="Emit JSON output")

    p_run = sub.add_parser("run", help="Execute a planned/approved workflow")
    p_run.add_argument("workflow_id", help="Workflow ID")
    p_run.add_argument("--db", default="relayos.db", help="SQLite state file")
    p_run.add_argument("--dry-run", action="store_true", help="Simulate connector execution")
    p_run.add_argument("--json", action="store_true", help="Emit JSON output")

    p_app = sub.add_parser("approve", help="Approve a workflow awaiting human sign-off")
    p_app.add_argument("workflow_id", help="Workflow ID")
    p_app.add_argument("--reviewer", required=True, help="Reviewer identifier")
    p_app.add_argument("--comment", default="", help="Optional approval note")
    p_app.add_argument("--db", default="relayos.db", help="SQLite state file")

    p_rej = sub.add_parser("reject", help="Reject a workflow awaiting human sign-off")
    p_rej.add_argument("workflow_id", help="Workflow ID")
    p_rej.add_argument("--reviewer", required=True, help="Reviewer identifier")
    p_rej.add_argument("--comment", default="", help="Optional rejection reason")
    p_rej.add_argument("--db", default="relayos.db", help="SQLite state file")

    p_stat = sub.add_parser("status", help="Inspect workflow status, steps, and audit log")
    p_stat.add_argument("workflow_id", help="Workflow ID")
    p_stat.add_argument("--db", default="relayos.db", help="SQLite state file")
    p_stat.add_argument("--json", action="store_true", help="Emit JSON output")

    p_rec = sub.add_parser("recover", help="Resume interrupted RUNNING or FAILED workflows")
    p_rec.add_argument("--db", default="relayos.db", help="SQLite state file")
    p_rec.add_argument("--dry-run", action="store_true", help="Simulate connector execution")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = RelayStore(args.db)

    try:
        if args.command == "plan":
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
            res = plan_workflow(store, spec)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"Planned {res['workflow_id']} -> status={res['status']} risk={res['risk_level']}")
            return 0 if res["status"] != "BLOCKED" else 1

        if args.command == "run":
            res = run_workflow(store, args.workflow_id, dry_run=args.dry_run)
            if args.json:
                print(
                    json.dumps(
                        {
                            "workflow_id": res.workflow_id,
                            "status": res.status,
                            "completed_steps": res.completed_steps,
                            "total_steps": res.total_steps,
                            "message": res.message,
                        },
                        indent=2,
                    )
                )
            else:
                print(f"[{res.status}] {res.workflow_id} ({res.completed_steps}/{res.total_steps}) - {res.message}")
            return 0 if res.status == "COMPLETED" else 1

        if args.command == "approve":
            status = approve_workflow(store, args.workflow_id, reviewer=args.reviewer, comment=args.comment)
            print(f"{args.workflow_id}: {status}")
            return 0

        if args.command == "reject":
            status = reject_workflow(store, args.workflow_id, reviewer=args.reviewer, comment=args.comment)
            print(f"{args.workflow_id}: {status}")
            return 0

        if args.command == "status":
            wf = store.get_workflow(args.workflow_id)
            if not wf:
                print(f"Error: Workflow not found: {args.workflow_id}", file=sys.stderr)
                return 2
            steps = store.get_steps(args.workflow_id)
            events = store.get_events(args.workflow_id)
            if args.json:
                print(json.dumps({"workflow": wf, "steps": steps, "events": events}, indent=2))
            else:
                print(f"{wf['id']} ({wf['name']}) -> {wf['status']} [risk={wf['risk_level']}]")
                for s in steps:
                    print(f"  {s['step_order']}. {s['name']} [{s['status']}]")
            return 0

        if args.command == "recover":
            results = recover_workflows(store, dry_run=args.dry_run)
            print(f"Recovered {len(results)} workflow(s)")
            for r in results:
                print(f"  - {r.workflow_id}: {r.status} ({r.completed_steps}/{r.total_steps})")
            return 0
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
