# RelayOS CLI Reference

## Help Output

```text
usage: relayos [-h] {plan,run,approve,reject,status,recover} ...

Policy-gated workflow orchestrator with approvals, SQLite state, and
connectors.

positional arguments:
  {plan,run,approve,reject,status,recover}
    plan                Compile and store a workflow plan from a JSON spec
    run                 Execute a planned/approved workflow
    approve             Approve a workflow awaiting human sign-off
    reject              Reject a workflow awaiting human sign-off
    status              Inspect workflow status, steps, and audit log
    recover             Resume interrupted RUNNING or FAILED workflows

options:
  -h, --help            show this help message and exit
```
