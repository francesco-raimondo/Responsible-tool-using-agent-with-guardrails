import os
import uuid
import requests
import streamlit as st

backend_url = os.getenv("BACKEND_URL", "http://backend:8000")

st.set_page_config(page_title="Chat", layout="centered")


def _handle_backend_response(data: dict) -> None:
    """Process /chat or /chat/resume response and update session state."""
    if data.get("status") == "pending_approval":
        st.session_state.pending_actions = data.get("pending_actions", [])
    else:
        st.session_state.pending_actions = None
        reply = data.get("reply", "")
        st.session_state.messages.append({"role": "assistant", "content": reply})


def chat_page():
    """Main multi-turn chat interface with HITL approval support."""
    st.title("Responsible Agent")

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "pending_actions" not in st.session_state:
        st.session_state.pending_actions = None

    with st.sidebar:
        st.caption(f"Session: `{st.session_state.session_id[:8]}`")

        if st.button("New Chat", width='stretch'):
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.session_state.pending_actions = None
            st.rerun()

        if st.button("Ping /health", width='stretch'):
            try:
                r = requests.get(f"{backend_url}/health", timeout=5)
                st.success(f"Status {r.status_code}: {r.json()}")
            except Exception as e:
                st.error(f"Error: {e}")

    # Render full chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Render HITL approval card if paused
    if st.session_state.pending_actions:
        with st.container(border=True):
            st.warning("Human approval required before executing the following action(s):")
            for action in st.session_state.pending_actions:
                st.markdown(
                    f"- **{action.get('tool')}** (risk: `{action.get('risk')}`) — {action.get('reason')}"
                )
                st.json(action.get("args", {}))

            col1, col2 = st.columns(2)
            with col1:
                if st.button("Approve", type="primary", width='stretch'):
                    try:
                        with st.spinner("Resuming..."):
                            r = requests.post(
                                f"{backend_url}/chat/resume",
                                json={
                                    "session_id": st.session_state.session_id,
                                    "decision": "approved",
                                },
                                timeout=120,
                            )
                        r.raise_for_status()
                        _handle_backend_response(r.json())
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
            with col2:
                if st.button("Reject", width='stretch'):
                    try:
                        with st.spinner("Resuming..."):
                            r = requests.post(
                                f"{backend_url}/chat/resume",
                                json={
                                    "session_id": st.session_state.session_id,
                                    "decision": "rejected",
                                },
                                timeout=120,
                            )
                        r.raise_for_status()
                        _handle_backend_response(r.json())
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

    # Chat input pinned at the bottom (disabled while waiting for HITL)
    if prompt := st.chat_input(
        "Type your message...", disabled=bool(st.session_state.pending_actions)
    ):
        st.session_state.messages.append({"role": "user", "content": prompt})
        try:
            with st.spinner("Thinking..."):
                r = requests.post(
                    f"{backend_url}/chat",
                    json={"prompt": prompt, "session_id": st.session_state.session_id},
                    timeout=120,
                )
            r.raise_for_status()
            _handle_backend_response(r.json())
            st.rerun()
        except requests.exceptions.ConnectionError:
            st.error("Backend not reachable. Is `docker compose up` running?")
        except requests.exceptions.HTTPError as e:
            st.error(f"HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            st.error(f"Error: {e}")


pg = st.navigation(
    [
        st.Page(chat_page, title="Chat"),
        st.Page("pages/Audit_Log.py", title="Audit Log"),
        st.Page("pages/Sandbox_Inspector.py", title="Sandbox Inspector"),
        st.Page("pages/Permissions.py", title="Permissions"),
    ]
)
pg.run()
