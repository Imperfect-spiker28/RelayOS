# RelayOS Architecture

## Source Modules

- `src/relayos/__init__.py`
- `src/relayos/approvals.py`
- `src/relayos/cli.py`
- `src/relayos/connectors.py`
- `src/relayos/engine.py`
- `src/relayos/planner.py`
- `src/relayos/policy.py`
- `src/relayos/storage.py`

## Design Principles
- Zero external runtime dependencies (Python standard library only where applicable).
- Deterministic exit codes (`0` pass, non-zero fail) for CI/CD integration.
- Machine-readable JSON output alongside human-readable terminal summaries.
