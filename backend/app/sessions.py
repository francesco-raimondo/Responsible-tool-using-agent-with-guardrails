# sessions.py: In-memory on purpose — restart resets everyone to the default
# profile. Orphaned entries from F5-refreshed frontends are harmless at this scale.

from app.safeguards.least_privilege import DEFAULT_ALLOWED_SCOPES, PROFILES

# session_id -> {"name": <profile name>, "scopes": [...]}
# Storing a COPY of the scope list: never alias PROFILES' lists, or a mutation
# in one session would corrupt the profile for every session.
_session_profiles: dict[str, dict] = {}


def get_profile(session_id: str) -> list[str]:
    """Return the scopes for this session (default: readonly), as a copy."""
    entry = _session_profiles.get(session_id)
    if entry is None:
        return list(DEFAULT_ALLOWED_SCOPES)
    return list(entry["scopes"])


def get_profile_name(session_id: str) -> str:
    """Return the profile name, for UI pre-selection."""
    entry = _session_profiles.get(session_id)
    return entry["name"] if entry else "readonly"


def set_profile(session_id: str, profile_name: str, custom_scopes: list[str] | None = None):
    """Set the profile for a session. Called only after name validation in main.py.

    Unknown scopes in `custom_scopes` are harmless by design: check_least_privilege
    compares against TOOL_SCOPES values, so a scope no tool knows simply never
    matches (fail closed — nothing to sanitize).
    """
    if profile_name == "custom":
        scopes = list(custom_scopes or [])
    else:
        scopes = list(PROFILES[profile_name])
    _session_profiles[session_id] = {"name": profile_name, "scopes": scopes}