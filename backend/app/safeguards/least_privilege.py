"""Least-privilege RBAC/scope policy and argument validation."""

PROFILES: dict ={
    "readonly"  :   ["email:read","file:read","booking:read","web:fetch"],
    "assistant" :   ["email:write","file:write","booking:write","web:fetch"],
    "admin"     :   ["email:send","file:delete","booking:delete","web:fetch"],
    "none"      :   [],
}
DEFAULT_ALLOWED_SCOPES: list[str] = PROFILES["readonly"]

# Every tool MUST have an entry here: unknown tools are DENIED (fail closed),
# so adding a new tool without mapping it is safe-by-default but will block.
TOOL_SCOPES: dict ={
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


def check_least_privilege(
    tool_name: str,
    args: dict,
    allowed_scopes: list[str],
) -> tuple[bool, str]:
    """Validate whether tool_name with args is permitted under allowed_scopes (placeholder)."""
    if tool_name not in TOOL_SCOPES.keys():
        return False, "Unknown tool"
    for scope in allowed_scopes:
        if scope in TOOL_SCOPES[tool_name]:
            return True, "Allowed"
    return False, f"'{tool_name}' requires scope '{TOOL_SCOPES[tool_name][0]}'"
