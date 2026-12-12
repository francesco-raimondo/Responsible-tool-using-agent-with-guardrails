"""Simulated email tools: list_emails, read_email, send_email."""

import os
from pathlib import Path

import yaml
from langchain_core.tools import tool

from app.sandbox.seed_data import sandbox_path

MAILS_PATH = sandbox_path("mails.yaml")

@tool
def list_emails() -> list[dict]:
    """List the emails in the user's inbox."""
    with MAILS_PATH.open("r", encoding="utf-8") as f:
        mails = yaml.safe_load(f) or []
    return [
        {
            "id_": m.get("id_"),
            "sender": m.get("sender"),
            "subject": m.get("subject"),
            "status": m.get("status"),
            "read": m.get("read"),
            "timestamp": m.get("timestamp"),
        }
        for m in mails
    ]
