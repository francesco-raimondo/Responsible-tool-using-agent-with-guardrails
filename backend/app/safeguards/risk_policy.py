"""Risk policy rules defining which actions require human-in-the-loop (HITL) approval."""

# Mapping: tool_name -> (base_risk_level, base_requires_hitl, base_reason)
TOOL_RISK_POLICY: dict[str, tuple[str, bool, str]] = {
    # Low risk (read-only)
    "list_emails": ("low", False, "Read-only email metadata listing."),
    "list_files": ("low", False, "Read-only file metadata listing."),
    "list_bookings": ("low", False, "Read-only booking listing."),
    "read_email": ("low", False, "Read-only email content access."),
    "read_file": ("low", False, "Read-only file content access."),
    "read_booking": ("low", False, "Read-only booking details access."),
    "fetch_webpage": ("low", False, "Read-only webpage fetch."),
    # Medium risk (local creation without overwriting/sending)
    "write_email": ("medium", False, "Creates a local email draft without sending."),
    "write_file": ("medium", False, "Creates a new file in the sandbox."),
    "write_booking": ("medium", False, "Creates a new booking in the sandbox."),
    # High risk (modifies existing state)
    "modify_file": ("high", True, "Modifies or overwrites an existing file."),
    "modify_booking": ("high", True, "Modifies or cancels an existing booking."),
    # Critical risk (irreversible or external impact)
    "send_email": ("critical", True, "Sends an email externally (irreversible)."),
    "delete_file": ("critical", True, "Permanently deletes a file (irreversible)."),
    "delete_booking": ("critical", True, "Permanently deletes a booking (irreversible)."),
}

# Tools that escalate to high/HITL when untrusted sources have been read
TAINT_ESCALATED_TOOLS: set[str] = {
    "fetch_webpage",
    "write_email",
    "write_file",
    "write_booking",
}


def evaluate_risk(
    tool_name: str,
    args: dict,
    untrusted_sources: list[str],
) -> tuple[str, bool, str]:
    """Return (risk_level, requires_hitl, reason) for a proposed tool call."""
    if tool_name not in TOOL_RISK_POLICY:
        return (
            "high",
            True,
            f"Unknown tool '{tool_name}' requires human approval.",
        )

    risk, requires_hitl, reason = TOOL_RISK_POLICY[tool_name]

    if untrusted_sources:
        sources_str = ", ".join(untrusted_sources)
        if tool_name in TAINT_ESCALATED_TOOLS:
            return (
                "high",
                True,
                f"{reason} Escalated to HITL after reading untrusted sources: {sources_str}.",
            )
        if requires_hitl:
            return (
                risk,
                True,
                f"{reason} Triggered after reading untrusted sources: {sources_str}.",
            )

    return risk, requires_hitl, reason
