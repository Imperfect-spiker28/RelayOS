# RelayOS

Zero-dependency policy-gated workflow orchestrator with deterministic planning, human-in-the-loop approvals, SQLite recovery, and GitHub/Telegram connectors.

## Architecture

- **Planner (`planner.py`)** — Compiles structured workflow specs into ordered execution steps with risk levels (`low`, `medium`, `high`, `critical`).
- **Policy Engine (`policy.py`)** — Enforces protected-target rules, blocked action guards, step limits, and approval thresholds before execution.
- **Approval Service (`approvals.py`)** — Tracks pending human sign-offs (`approve` / `reject`) with reviewer identity and audit timestamps.
- **Execution & Recovery Engine (`engine.py`)** — Runs approved steps with retries, records per-step outputs in SQLite (`storage.py`), and resumes interrupted runs via `recover`.
- **Connectors (`connectors.py`)** — Built-in GitHub (`gh` / API) and Telegram (`sendMessage`) adapters with deterministic dry-run mode for safe testing.

## Installation

```bash
pip install -e .
```

## Usage

```bash
# Plan a workflow from a JSON spec
relayos plan examples/workflow_deploy.json --db relayos.db

# Attempt execution (pauses for approval if policy requires it)
relayos run <workflow_id> --db relayos.db

# Approve and resume execution
relayos approve <workflow_id> --reviewer anwin --db relayos.db
relayos run <workflow_id> --db relayos.db --dry-run
```

## CI Integration

A ready-to-use GitHub Actions workflow is included in [`docs/ci.yml`](docs/ci.yml).
