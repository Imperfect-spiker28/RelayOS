"""GitHub, Telegram, and shell connectors with safe dry-run execution."""

from __future__ import annotations

import json
import os
import subprocess
import urllib.request
from typing import Any, Dict


def execute_connector(connector: str, action: str, payload: Dict[str, Any], dry_run: bool = False) -> Dict[str, Any]:
    """Dispatch a workflow step to its connector."""
    conn = connector.lower()
    act = action.lower()

    if dry_run:
        return {
            "dry_run": True,
            "connector": conn,
            "action": act,
            "payload": payload,
            "status": "simulated_ok",
        }

    if conn == "shell" and act == "echo":
        return {"message": str(payload.get("message", "")), "status": "ok"}

    if conn == "github":
        repo = str(payload.get("repo", ""))
        if not repo:
            raise ValueError("GitHub connector requires 'repo' in payload.")
        if act == "create_issue":
            title = str(payload.get("title", "RelayOS Automated Issue"))
            body = str(payload.get("body", ""))
            proc = subprocess.run(
                ["gh", "issue", "create", "--repo", repo, "--title", title, "--body", body],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or "gh issue create failed")
            return {"url": proc.stdout.strip(), "status": "ok"}

    if conn == "telegram" and act == "send_message":
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        chat_id = str(payload.get("chat_id") or os.environ.get("TELEGRAM_CHAT_ID", ""))
        text = str(payload.get("text", ""))
        if not token or not chat_id:
            raise ValueError("TELEGRAM_BOT_TOKEN and chat_id are required for live Telegram sends.")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    raise ValueError(f"Unsupported live connector action: {conn}.{act}")
