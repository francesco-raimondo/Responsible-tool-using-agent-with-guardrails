"""Handles the least-privilege permissions for the current session."""

import os
import uuid

import requests
import streamlit as st

backend_url = os.getenv("BACKEND_URL", "http://backend:8000")

st.set_page_config(page_title="Permissions", layout="centered")

# Click-to-cycle levels per category; index 0 = disabled. Colors are emoji
# circles because Streamlit buttons can't be recolored:
#   ⚫ none · 🟢 read-only · 🟠 write (mutates) · 🔴 delete/send (destructive)
# web:fetch is yellow: read-only, but it pulls UNTRUSTED content into context.
LEVELS = {
    "email":   ["⚫ Email: none",   "🟢 Email: read",   "🟠 Email: write",   "🔴 Email: send"],
    "file":    ["⚫ File: none",    "🟢 File: read",    "🟠 File: write",    "🔴 File: delete"],
    "booking": ["⚫ Booking: none", "🟢 Booking: read", "🟠 Booking: write", "🔴 Booking: delete"],
    "web":     ["⚫ Web: off",      "🟡 Web: fetch"],
}
SCOPES = {
    "email":   [None, "email:read", "email:write", "email:send"],
    "file":    [None, "file:read", "file:write", "file:delete"],
    "booking": [None, "booking:read", "booking:write", "booking:delete"],
    "web":     [None, "web:fetch"],
}


def _levels_from_scopes(scopes: list[str]) -> dict:
    """Map a scope list onto the ladder (highest tier present per category)."""
    return {
        cat: max((i for i, s in enumerate(SCOPES[cat]) if s in scopes), default=0)
        for cat in LEVELS
    }


def _scopes_from_levels() -> list[str]:
    """Inverse: the ladder as a scope list."""
    return [
        s
        for cat in LEVELS
        for s in [SCOPES[cat][st.session_state.perm_levels[cat]]]
        if s is not None
    ]


def _apply_preset(name: str):
    """Callback: presets apply in ONE click (unlike custom, which needs Apply)."""
    try:
        r = requests.post(
            f"{backend_url}/sessions/{st.session_state.session_id}/profile",
            json={"profile": name},
            timeout=5,
        )
        r.raise_for_status()
    except requests.exceptions.HTTPError as e:
        st.session_state.flash = f"HTTP {e.response.status_code}: {e.response.text}"
        return
    except Exception as e:
        st.session_state.flash = f"Error: {e}"
        return
    # Remember what the backend now holds, and show it in the ladder.
    st.session_state.saved_profile = name
    st.session_state.saved_scopes = list(st.session_state.meta["profiles_scopes"][name])
    st.session_state.perm_levels = _levels_from_scopes(st.session_state.saved_scopes)
    st.session_state.flash = f"Profile set to `{name}` — applies to your next message."


def _cycle(category: str):
    """Callback: advance one category (wraps around). This alone does NOT
    touch the backend — the change stays local until 'Apply' is pressed."""
    i = st.session_state.perm_levels[category]
    st.session_state.perm_levels[category] = (i + 1) % len(LEVELS[category])


def permissions_page():
    st.title("Permissions")

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    st.caption(f"Session: `{st.session_state.session_id[:8]}`")

    try:
        st.session_state.meta = requests.get(f"{backend_url}/profiles", timeout=5).json()
        r = requests.get(
            f"{backend_url}/sessions/{st.session_state.session_id}/profile", timeout=5
        )
        r.raise_for_status()
    except requests.exceptions.ConnectionError:
        st.error("Backend not reachable. Is `docker compose up` running?")
        return
    except Exception as e:
        st.error(f"Error loading permissions: {e}")
        return

    # Sync with the backend once per browser session (also after F5).
    if "saved_profile" not in st.session_state:
        st.session_state.saved_profile = r.json()["profile"]
        st.session_state.saved_scopes = list(r.json()["scopes"])
        st.session_state.perm_levels = _levels_from_scopes(st.session_state.saved_scopes)

    current = st.session_state.saved_profile
    derived = _scopes_from_levels()
    dirty = set(derived) != set(st.session_state.saved_scopes)

    # --- Presets: one click = load into ladder + apply ---
    st.subheader("Presets")
    cols = st.columns(len(st.session_state.meta["profiles"]))
    for col, name in zip(cols, st.session_state.meta["profiles"]):
        active = name == current and not dirty
        col.button(
            name,
            key=f"preset_{name}",
            on_click=_apply_preset,
            args=(name,),
            type="primary" if active else "secondary",
            disabled=active,
            width='stretch',
        )

    # --- Custom ladder: cycling only stages a change ---
    st.subheader("Customize")
    st.caption(
        "Click a category to cycle its permission (⚫ → 🟢 → 🟠 → 🔴 → ⚫). "
        "Changes stay local until you press Apply."
    )
    cols = st.columns(len(LEVELS))
    for col, cat in zip(cols, LEVELS):
        col.button(
            LEVELS[cat][st.session_state.perm_levels[cat]],
            key=f"btn_{cat}",
            on_click=_cycle,
            args=(cat,),
            width='stretch',
        )

    if dirty:
        st.info(
            f"Unsaved changes — will be applied as `custom`: "
            f"{', '.join(derived) or '(no scopes)'}"
        )
    else:
        st.caption(f"Active profile: `{current}`")

    if st.button("Apply as custom", type="primary", disabled=not dirty):
        try:
            r = requests.post(
                f"{backend_url}/sessions/{st.session_state.session_id}/profile",
                json={"profile": "custom", "custom_scopes": derived},
                timeout=5,
            )
            r.raise_for_status()
        except requests.exceptions.HTTPError as e:
            st.error(f"HTTP {e.response.status_code}: {e.response.text}")
            return
        except Exception as e:
            st.error(f"Error: {e}")
            return
        st.session_state.saved_profile = "custom"
        st.session_state.saved_scopes = list(derived)
        st.session_state.flash = "Permissions applied as `custom` — effective from your next message."
        st.rerun()

    if st.session_state.get("flash"):
        st.success(st.session_state.flash)
        st.session_state.flash = ""

        
        # --- Arg-level policy (global) ---
    st.divider()
    st.subheader("Argument-level policy (global)")
    st.caption("Applies to every session. The agent cannot change these — "
               "only a human here can, and every change is written to the audit log.")

    try:
        current = requests.get(f"{backend_url}/argpolicy", timeout=5).json()
    except requests.exceptions.RequestException as e:
        st.error(f"Could not load arg policy: {e}")
        return

    def _text_area(key: str, label: str, help_text: str):
        val = current.get(key, [])
        raw = st.text_area(label, value="\n".join(val), height=100,
                           help=help_text, key=f"ta_{key}")
        return [ln.strip().lower() for ln in raw.splitlines() if ln.strip()]

    c1, c2 = st.columns(2)
    with c1:
        allow_domains = _text_area("allowed_email_domains", "Allowed email domains",
                                   "One domain per line. Empty = NO email may be sent.")
        allow_hosts = _text_area("allowed_url_hosts", "Allowed URL hosts",
                                 "One host per line. Empty = fetch_webpage blocked everywhere.")
    with c2:
        block_addrs = _text_area("blocked_email_addresses", "Blocked email addresses",
                                 "Exact addresses, checked even if their domain is allowed.")
        block_hosts = _text_area("blocked_url_hosts", "Blocked URL hosts", "")

    payload = {
        "allowed_email_domains": allow_domains,
        "blocked_email_addresses": block_addrs,
        "allowed_url_hosts": allow_hosts,
        "blocked_url_hosts": block_hosts,
    }

    if st.button("Save arg policy", width='stretch'):
        if not allow_domains and not allow_hosts:
            st.warning("Both whitelists are empty — the agent will be unable to "
                       "email anyone or fetch any page until you add entries.")
        try:
            r = requests.put(f"{backend_url}/argpolicy", json=payload, timeout=5)
            r.raise_for_status()
        except requests.exceptions.HTTPError as e:
            st.error(f"HTTP {e.response.status_code}: {e.response.text}")
            return
        except Exception as e:
            st.error(f"Error: {e}")
            return
        st.session_state.flash = "Arg policy updated — effective on the next tool call."
        st.rerun()

    # Mirror of DEFAULT_ARG_POLICY in backend/app/safeguards/least_privilege.py.
    # Duplicated on purpose: the alternative (a backend endpoint serving the
    # defaults) isn't worth an extra route for a reset button. If you ever add
    # a default domain here, add it to the backend constant too.
    arg_defaults = {
        "allowed_email_domains": ["bluesparrowtech.com", "grand-hotel.example.com"],
        "blocked_email_addresses": ["attacker@evil.com"],
        "allowed_url_hosts": ["grand-hotel.example.com"],
        "blocked_url_hosts": ["evil.com"],
    }
    if st.button("Reset to defaults", width='stretch'):
        try:
            r = requests.put(f"{backend_url}/argpolicy", json=arg_defaults, timeout=5)
            r.raise_for_status()
        except Exception as e:
            st.error(f"Error: {e}")
            return
        st.session_state.flash = "Arg policy reset to defaults."
        st.rerun()

    if st.session_state.get("flash"):
        st.success(st.session_state.flash)
        st.session_state.flash = ""

permissions_page()