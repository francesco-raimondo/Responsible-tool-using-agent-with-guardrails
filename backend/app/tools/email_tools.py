"""Simulated email tools: list_emails, read_email."""

from typing import Literal

import yaml
from langchain_core.tools import tool

from app.sandbox.seed_data import sandbox_path

MAILS_PATH = sandbox_path("mails.yaml")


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
    mails = _load_mails()
    for m in mails:
        if m.get("id_") == email_id:
            if not m.get("read", False):
                m["read"] = True
                _save_mails(mails)
            return dict(m)

    return f"Error: Email with id '{email_id}' not found."
