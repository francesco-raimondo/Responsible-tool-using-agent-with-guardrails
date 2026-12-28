"""Structured JSONL audit logger writing to AUDIT_LOG_PATH.

Event vocabulary — writer (graph.py, main.py) and reader
(frontend/pages/Audit_Log.py) must not drift apart:
    least_privilege_blocked  scope denied or argument rejected
    hitl_requested           action routed to human approval
    hitl_approved / _rejected human decision on a pending action
    tool_executed            tool actually ran
    policy_changed           /argpolicy PUT (session_id == "admin")
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings

AUDIT_LOG_PATH = Path(settings.AUDIT_LOG_PATH)   # default /code/logs/audit.jsonl


def log_event(session_id: str, event_type: str, details: dict) -> None:
    """Append one JSON line. Never raises: a broken audit trail is an
    incident (loud on stderr), not a reason to crash the agent."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "session_id": session_id,
        "event_type": event_type,
        "details": details,
    }
    try:
        AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        # Deliberate open-write-close per event: survives a crash between
        # events, no held file handle. default=str guards non-JSON-ables.
        with AUDIT_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    except OSError as exc:
        print(f"AUDIT LOG WRITE FAILED ({event_type}): {exc}", file=sys.stderr)