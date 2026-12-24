"""Least-privilege RBAC/scope policy and argument validation."""

DEFAULT_ALLOWED_SCOPES: list[str] = []


def check_least_privilege(
    tool_name: str,
    args: dict,
    allowed_scopes: list[str],
) -> tuple[bool, str]:
    """Validate whether tool_name with args is permitted under allowed_scopes (placeholder)."""
    return True, "allowed (placeholder)"
