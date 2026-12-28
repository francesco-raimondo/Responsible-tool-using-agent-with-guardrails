"""Audit log viewer: reads the backend's JSONL audit trail directly from
the read-only mount (same pattern as Sandbox_Inspector — no API needed)."""

import json
import os
import time
from collections import Counter
from pathlib import Path

import streamlit as st

AUDIT_LOG_PATH = Path(os.getenv("AUDIT_LOG_PATH", "/code/logs/audit.jsonl"))

st.set_page_config(page_title="Audit Log", layout="wide")

# Emoji badges because Streamlit can't recolor markdown text (same trick as
# the Permissions page). Unknown event types fall back to a plain label.
BADGES = {
    "least_privilege_blocked": "🔴 least_privilege_blocked",
    "hitl_requested":          "🟡 hitl_requested",
    "hitl_approved":           "🟢 hitl_approved",
    "hitl_rejected":           "🟠 hitl_rejected",
    "tool_executed":           "🔵 tool_executed",
    "policy_changed":          "🟣 policy_changed",
}
SAFETY_CRITICAL = {"least_privilege_blocked", "hitl_requested", "policy_changed"}


def load_events() -> tuple[list[dict], int]:
    """Parse the JSONL file. Unparseable lines are counted, never crash
    the page — a half-written last line during a write must not break the UI."""
    if not AUDIT_LOG_PATH.exists():
        return [], 0
    events, skipped = [], 0
    with AUDIT_LOG_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
                if not isinstance(ev, dict) or "event_type" not in ev:
                    raise ValueError("missing event_type")
                events.append(ev)
            except (json.JSONDecodeError, ValueError):
                skipped += 1
    return events, skipped


st.title("Audit Log")

auto_refresh = st.checkbox("Auto-refresh (5 s)", value=False)
if st.button("Refresh"):
    st.rerun()

events, skipped = load_events()

if not events:
    # Explicit empty state: a broken logger must be distinguishable
    # from an idle one.
    st.info(f"No audit events yet (`{AUDIT_LOG_PATH}` missing or empty). "
            "Run the agent and come back.")
    st.stop()

if skipped:
    st.warning(f"{skipped} line(s) could not be parsed and were skipped.")

# --- Filters (event types populated FROM the file, not hardcoded, so new
# --- event types like policy_changed appear automatically) ---
all_types = sorted({e["event_type"] for e in events})
all_sessions = sorted({str(e.get("session_id", "?")) for e in events})

col1, col2, col3 = st.columns([2, 2, 3])
with col1:
    types = st.multiselect("Event types", all_types, default=all_types)
with col2:
    sess = st.selectbox("Session", ["All"] + all_sessions)
with col3:
    query = st.text_input("Search (session, tool, reason, details…)").strip().lower()

# Newest first — reverse the file once, then filter.
filtered = [e for e in reversed(events)]
if sess != "All":
    filtered = [e for e in filtered if str(e.get("session_id", "?")) == sess]
if types != all_types:
    filtered = [e for e in filtered if e["event_type"] in set(types)]
if query:
    filtered = [e for e in filtered
                if query in json.dumps(e, default=str).lower()]

# --- Summary metrics: this doubles as report data ---
st.subheader("Summary")
counts = Counter(e["event_type"] for e in filtered)
cols = st.columns(len(all_types) + 1)
for col, t in zip(cols, all_types):
    col.metric(BADGES.get(t, t).split(" ", 1)[-1], counts.get(t, 0))
cols[-1].metric("Total shown", len(filtered))

st.caption(f"{len(filtered)} of {len(events)} events shown.")

# --- Event list ---
if not filtered:
    st.info("No events match the current filters.")
    st.stop()

for ev in filtered:
    etype = ev["event_type"]
    sid = str(ev.get("session_id", "?"))
    sid_disp = "admin" if sid == "admin" else f"{sid[:8]}"
    details = ev.get("details", {})
    tool = details.get("tool", "")
    label = f"`{ev.get('ts', '?')}` · {BADGES.get(etype, etype)} · session `{sid_disp}`"
    if tool:
        label += f" · `{tool}`"
    if etype in SAFETY_CRITICAL:
        label += " ⚠️"
    with st.expander(label, expanded=False):
        if etype in ("hitl_approved", "hitl_rejected"):
            action = details.get("action", {})
            c1, c2 = st.columns(2)
            c1.write(f"**Tool:** `{action.get('tool', '?')}`")
            c2.write(f"**Risk:** `{action.get('risk', '?')}`")
            st.write(f"**Reason:** {action.get('reason', '—')}")
        if etype == "policy_changed":
            c1, c2 = st.columns(2)
            with c1:
                st.write("**Old policy**")
                st.json(details.get("old", {}))
            with c2:
                st.write("**New policy**")
                st.json(details.get("new", {}))
        else:
            st.json(details)

if auto_refresh:
    time.sleep(5)
    st.rerun()