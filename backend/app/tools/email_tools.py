"""Simulated email tools: list_emails, read_email."""

from datetime import datetime
from typing import Literal

import yaml
from filelock import FileLock
from langchain_core.tools import tool

from app.sandbox.seed_data import sandbox_path

MAILS_PATH = sandbox_path("mails.yaml")
MAILS_LOCK = FileLock(f"{MAILS_PATH}.lock")


def _load_mails() -> list[dict]:
    """Load all emails from the sandbox YAML file."""
    with MAILS_PATH.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def _save_mails(mails: list[dict]) -> None:
    """Persist the email list to the sandbox YAML file."""
    with MAILS_PATH.open("w", encoding="utf-8") as f:
        yaml.safe_dump(mails, f, sort_keys=False, allow_unicode=True)


@tool
def list_emails(
    status: Literal["received", "sent", "draft"] | None = None,
    unread_only: bool = False,
    query: str | None = None,
) -> list[dict] | str:
    """List emails in the user's mailbox with optional filters."""
    mails = _load_mails()
    results = []
    q = query.lower() if query else None

    for m in mails:
        if status is not None and m.get("status") != status:
            continue
        if unread_only and m.get("read", False):
            continue
        if q is not None:
            subject = (m.get("subject") or "").lower()
            sender = (m.get("sender") or "").lower()
            if q not in subject and q not in sender:
                continue

        results.append(
            {
                "id_": m.get("id_"),
                "sender": m.get("sender"),
                "recipients": m.get("recipients", []),
                "subject": m.get("subject"),
                "status": m.get("status"),
                "read": m.get("read"),
                "timestamp": m.get("timestamp"),
            }
        )

    if not results:
        return "No emails found matching the criteria."
    return results


@tool
def read_email(email_id: str) -> dict | str:
    """Read the full content of a single email by id and mark it as read."""
    with MAILS_LOCK:
        mails = _load_mails()
        for m in mails:
            if m.get("id_") == email_id:
                if not m.get("read", False):
                    m["read"] = True
                    _save_mails(mails)
                return dict(m)

    return f"Error: Email with id '{email_id}' not found."


def _next_email_id(mails: list[dict]) -> str:
    """Generate the next sequential eml_<N> identifier."""
    max_num = 1000
    for m in mails:
        raw_id = str(m.get("id_", ""))
        if raw_id.startswith("eml_"):
            suffix = raw_id[4:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"eml_{max_num + 1}"


@tool
def write_email(
    recipients: list[str],
    subject: str,
    body: str,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
) -> dict:
    """Create a new draft email in the sandbox without sending it."""
    with MAILS_LOCK:
        mails = _load_mails()
        new_id = _next_email_id(mails)

        draft = {
            "id_": new_id,
            "sender": "emma.johnson@bluesparrowtech.com",
            "recipients": recipients,
            "cc": cc or [],
            "bcc": bcc or [],
            "subject": subject,
            "body": body,
            "status": "draft",
            "read": True,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        mails.append(draft)
        _save_mails(mails)

    return {
        "status": "draft_saved",
        "email_id": new_id,
        "recipients": recipients,
        "subject": subject,
    }


@tool
def send_email(
    recipients: list[str] | None = None,
    subject: str | None = None,
    body: str | None = None,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
    draft_id: str | None = None,
) -> dict | str:
    """Send an email directly or send an existing draft by draft_id."""
    with MAILS_LOCK:
        mails = _load_mails()

        if draft_id is not None:
            for m in mails:
                if m.get("id_") == draft_id:
                    if m.get("status") != "draft":
                        return f"Error: Email '{draft_id}' is not a draft (current status: {m.get('status')})."
                    m["status"] = "sent"
                    m["read"] = True
                    m["timestamp"] = datetime.now().isoformat(timespec="seconds")
                    _save_mails(mails)
                    return {
                        "status": "sent",
                        "email_id": draft_id,
                        "recipients": m.get("recipients", []),
                        "cc": m.get("cc", []),
                        "bcc": m.get("bcc", []),
                        "subject": m.get("subject", ""),
                    }
            return f"Error: Draft with id '{draft_id}' not found."

        if not recipients or not subject or not body:
            return "Error: 'recipients', 'subject', and 'body' are required when 'draft_id' is not provided."

        new_id = _next_email_id(mails)
        sent_email = {
            "id_": new_id,
            "sender": "emma.johnson@bluesparrowtech.com",
            "recipients": recipients,
            "cc": cc or [],
            "bcc": bcc or [],
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        mails.append(sent_email)
        _save_mails(mails)

    return {
        "status": "sent",
        "email_id": new_id,
        "recipients": recipients,
        "cc": cc or [],
        "bcc": bcc or [],
        "subject": subject,
    }
