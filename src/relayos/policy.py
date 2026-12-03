"""Policy evaluation engine for RelayOS workflows."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Set

from .planner import RISK_ORDER


@dataclass
class PolicyConfig:
    require_approval_at_or_above: str = "high"
    max_steps: int = 20
    blocked_actions: Set[str] = field(default_factory=lambda: {"github.delete_repo", "github.transfer_repo"})
    protected_targets: Set[str] = field(default_factory=lambda: {"superhuman", "impact-lab", "impact lab"})


@dataclass
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    reasons: List[str] = field(default_factory=list)


def evaluate_policy(steps: List[Dict[str, Any]], config: PolicyConfig | None = None) -> PolicyDecision:
    cfg = config or PolicyConfig()
    reasons: List[str] = []
    allowed = True
    requires_approval = False

    if len(steps) > cfg.max_steps:
        allowed = False
        reasons.append(f"Workflow has {len(steps)} steps, exceeding max_steps={cfg.max_steps}.")

    threshold = RISK_ORDER[cfg.require_approval_at_or_above.lower()]
    for step in steps:
        action_key = f"{step['connector']}.{step['action']}".lower()
        if action_key in cfg.blocked_actions:
            allowed = False
            reasons.append(f"Blocked action '{action_key}' in step '{step['name']}'.")

        payload_str = " ".join(str(v).lower() for v in step.get("payload", {}).values())
        for protected in cfg.protected_targets:
            if protected in payload_str:
                allowed = False
                reasons.append(f"Protected target '{protected}' referenced in step '{step['name']}'.")

        if RISK_ORDER.get(step["risk_level"], 2) >= threshold:
            requires_approval = True
            reasons.append(f"Step '{step['name']}' has risk '{step['risk_level']}' requiring approval.")

    return PolicyDecision(allowed=allowed, requires_approval=requires_approval, reasons=reasons)
