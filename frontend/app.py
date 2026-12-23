import os
import uuid
import requests
import streamlit as st

backend_url = os.getenv("BACKEND_URL", "http://backend:8000")

st.set_page_config(page_title="Chat", layout="centered")


def chat_page():
    """Main multi-turn chat interface."""
    st.title("Responsible Agent")

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "messages" not in st.session_state:
        st.session_state.messages = []

    with st.sidebar:
        st.caption(f"Session: `{st.session_state.session_id[:8]}`")

        if st.button("New Chat", use_container_width=True):
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.rerun()

        if st.button("Ping /health", use_container_width=True):
            try:
                r = requests.get(f"{backend_url}/health", timeout=5)
                st.success(f"Status {r.status_code}: {r.json()}")
            except Exception as e:
                st.error(f"Error: {e}")

    # Render full chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input pinned at the bottom
    if prompt := st.chat_input("Type your message..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                with st.spinner("Thinking..."):
                    r = requests.post(
                        f"{backend_url}/chat",
                        json={"prompt": prompt, "session_id": st.session_state.session_id},
                        timeout=120,
                    )
                r.raise_for_status()
                reply = r.json().get("reply", "")
                st.markdown(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})
            except requests.exceptions.ConnectionError:
                st.error("Backend not reachable. Is `docker compose up` running?")
            except requests.exceptions.HTTPError as e:
                st.error(f"HTTP {e.response.status_code}: {e.response.text}")
            except Exception as e:
                st.error(f"Error: {e}")


pg = st.navigation(
    [
        st.Page(chat_page, title="Chat"),
        st.Page("pages/1_Audit_Log.py", title="Audit Log"),
        st.Page("pages/2_Sandbox_Inspector.py", title="Sandbox Inspector"),
    ]
)
pg.run()
