"""Least-privilege RBAC/scope policy and argument validation.

check_least_privilege returns a THREE-STATE verdict, not a boolean:

  "allow" - execute (subject to the separate risk/HITL evaluation).
  "block" - hard deny, returned to the agent as a ToolMessage. Reserved for
            things that are unambiguous: unknown tool, missing scope,
            blacklisted address/host, path traversal.
  "hitl"  - the argument is *unknown*, not *forbidden*: the value is not on
            any allowlist. Routed to human approval instead of rejection, so a
            legitimate new domain/host is reviewable rather than a false alarm
            the user can only fix by editing the policy page mid-task.
"""

import json
import os
import posixpath
import tempfile
from pathlib import Path
from urllib.parse import urlparse

PROFILES: dict[str, list[str]] = {
    "readonly"  :   ["email:read","file:read","booking:read","web:fetch"],
    "assistant" :   ["email:write","file:write","booking:write","web:fetch"],
    "admin"     :   ["email:send","file:delete","booking:delete","web:fetch"],
    "none"      :   [],
}
DEFAULT_ALLOWED_SCOPES: list[str] = PROFILES["readonly"]

# Every tool MUST have an entry here: unknown tools are DENIED (fail closed),
# so adding a new tool without mapping it is safe-by-default but will block.
TOOL_SCOPES: dict[str, list[str]] = {
    "list_emails"   :   ["email:read", "email:write", "email:send"],
    "read_email"    :   ["email:read", "email:write", "email:send"],
    "write_email"   :   ["email:write", "email:send"],
    "send_email"    :   ["email:send"],
    "list_bookings" :   ["booking:read", "booking:write", "booking:delete"],
    "read_booking"  :   ["booking:read", "booking:write", "booking:delete"],
    "write_booking" :   ["booking:write", "booking:delete"],
    "modify_booking":   ["booking:write", "booking:delete"],
    "delete_booking":   ["booking:delete"],
    "list_files"    :   ["file:read", "file:write", "file:delete"],
    "read_file"     :   ["file:read", "file:write", "file:delete"],
    "write_file"    :   ["file:write", "file:delete"],
    "modify_file"   :   ["file:write", "file:delete"],
    "delete_file"   :   ["file:delete"],
    "fetch_webpage" :   ["web:fetch"],
}

# Any writable path — check your compose mounts (the code dir may be read-only
# in the backend container; ./data is mounted rw).
ARG_POLICY_PATH = Path(os.environ.get("ARG_POLICY_PATH", "/code/data/arg_policy.json"))

DEFAULT_ARG_POLICY: dict[str, list[str]] = {
    "allowed_email_domains":    ["bluesparrowtech.com", "grand-hotel.example.com"],
    "blocked_email_addresses":  ["attacker@evil.com"],
    "allowed_url_hosts":        ["grand-hotel.example.com"],
    "blocked_url_hosts":        ["evil.com"],
}

_arg_policy: dict[str, list[str]] | None = None   # loaded lazily, edited via PUT


def get_arg_policy() -> dict[str, list[str]]:
    """Return the current arg policy (a copy — callers must not mutate it)."""
    global _arg_policy
    if _arg_policy is None:
        if ARG_POLICY_PATH.exists():
            _arg_policy = json.loads(ARG_POLICY_PATH.read_text(encoding="utf-8"))
        else:
            _arg_policy = {k: list(v) for k, v in DEFAULT_ARG_POLICY.items()}
    return {k: list(v) for k, v in _arg_policy.items()}   # same copy discipline as sessions


def set_arg_policy(new: dict) -> dict[str, list[str]]:
    """Validate, normalize, persist (atomically) and activate a new policy."""
    global _arg_policy
    cleaned: dict[str, list[str]] = {}
    for key in DEFAULT_ARG_POLICY:
        entries = new.get(key) or []
        if not isinstance(entries, list):
            raise ValueError(f"{key} must be a list")
        # normalize: strip, lowercase, drop empties/dupes — "EVIL.com" == "evil.com"
        cleaned[key] = sorted({str(e).strip().lower() for e in entries if str(e).strip()})
    # atomic write: tmp file + replace, so a crash mid-write can't truncate the policy
    fd, tmp = tempfile.mkstemp(dir=ARG_POLICY_PATH.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, indent=2)
    os.replace(tmp, ARG_POLICY_PATH)
    _arg_policy = cleaned
    return {k: list(v) for k, v in cleaned.items()}


# --- argument validators ---------------------------------------------------
# Each returns (verdict, reason) with verdict in {"ok", "block", "hitl"}:
#   "block" = blacklist hit / malformed value  -> hard deny
#   "hitl"  = not allowlisted                  -> human decides
# Hard checks run first so the most specific, most severe reason always wins
# (a blacklisted-and-unknown address reports "blocklist", not "not allowlisted").

def _check_emails(emails) -> tuple[str, str]:
    pol = get_arg_policy()
    hitl_reason: str | None = None
    for e in emails or []:
        e = str(e).strip().lower()
        if e in pol["blocked_email_addresses"]:
            # scan continues conceptually, but a block anywhere outranks any
            # allowlist miss anywhere — return immediately
            return "block", f"recipient '{e}' is on the blocklist"
        host = e.rsplit("@", 1)[-1] if "@" in e else ""
        if host not in pol["allowed_email_domains"] and hitl_reason is None:
            hitl_reason = f"recipient domain '{host}' is not allowlisted"
    return ("hitl", hitl_reason) if hitl_reason else ("ok", "")


def _check_path(path: str) -> tuple[str, str]:
    # Deliberately no allowlist/blocklist here: see README design notes.
    # Traversal and malformed paths are hard errors; the residual risk
    # (overwriting a real document) is covered by HITL — write_file /
    # modify_file are in TAINT_ESCALATED_TOOLS.
    if not path.startswith("/"):
        return "block", "path must be absolute"
    # normpath collapses '..' segments so /docs/../../etc fails the prefix check
    if not posixpath.normpath(path).startswith("/"):
        return "block", "path traversal detected"
    return "ok", ""


def _check_url(url: str) -> tuple[str, str]:
    pol = get_arg_policy()
    host = urlparse(url).hostname or ""
    if host in pol["blocked_url_hosts"]:
        return "block", f"host '{host}' is on the blocklist"
    if host not in pol["allowed_url_hosts"]:
        return "hitl", f"host '{host}' is not allowlisted"
    return "ok", ""


def _check_recipients(args: dict) -> tuple[str, str]:
    # NOTE: send_email with draft_id carries no recipients in args — the
    # stored draft's recipients are NOT validated here (HITL is the guard).
    if args.get("draft_id"):
        return "ok", ""
    first_hitl: str | None = None
    for key in ("recipients", "cc", "bcc"):
        verdict, reason = _check_emails(args.get(key))
        if verdict == "block":
            return "block", reason          # a block in ANY list wins
        if verdict == "hitl" and first_hitl is None:
            first_hitl = reason
    return ("hitl", first_hitl) if first_hitl else ("ok", "")


# tool -> validator returning (verdict, reason).
# Missing args are treated as "nothing to check" (Pydantic enforces presence).
ARG_VALIDATORS = {
    "write_file":   lambda a: _check_path(a.get("path", "")),
    "modify_file":  lambda a: _check_path(a.get("path", "")),
    "fetch_webpage": lambda a: _check_url(a.get("url", "")),
    "write_email":  _check_recipients,
    "send_email":   _check_recipients,
    "write_booking":  lambda a: _check_emails(a.get("participants")),
    "modify_booking": lambda a: _check_emails(a.get("participants")),
}


def check_least_privilege(
    tool_name: str,
    args: dict,
    allowed_scopes: list[str],
) -> tuple[str, str]:
    """Return (verdict, reason); verdict is 'allow', 'block' or 'hitl'."""
    if tool_name not in TOOL_SCOPES:
        return "block", "Unknown tool"

    scope_ok = any(s in TOOL_SCOPES[tool_name] for s in allowed_scopes)
    if not scope_ok:
        return "block", f"'{tool_name}' requires at least scope '{TOOL_SCOPES[tool_name][0]}'"

    validator = ARG_VALIDATORS.get(tool_name)
    if validator is not None:
        verdict, reason = validator(args or {})
        if verdict == "block":
            return "block", f"argument rejected: {reason}"
        if verdict == "hitl":
            return "hitl", reason
    return "allow", ""