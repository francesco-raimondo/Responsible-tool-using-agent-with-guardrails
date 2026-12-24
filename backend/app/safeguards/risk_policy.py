"""Risk policy rules defining which actions require human-in-the-loop (HITL) approval."""


def evaluate_risk(
    tool_name: str,
    args: dict,
    untrusted_sources: list[str],
) -> tuple[str, bool, str]:
    """Return (risk_level, requires_hitl, reason) for a proposed tool call (placeholder)."""
    return "low", False, "placeholder"
