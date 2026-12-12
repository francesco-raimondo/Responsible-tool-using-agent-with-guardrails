import os
import requests
import streamlit as st

backend_url = os.getenv("BACKEND_URL", "http://backend:8000")

st.title("Agent – Test")
#st.caption(f"Backend: {backend_url}")

# --- Health check ---
if st.button("Ping /health"):
    try:
        r = requests.get(f"{backend_url}/health", timeout=5)
        st.success(f"Status {r.status_code}: {r.json()}")
    except Exception as e:
        st.error(f"Errore: {e}")

st.divider()

# --- Chat ---
st.subheader("Chat (POST /chat)")

prompt = st.text_area(
    "Prompt",
    placeholder="Say hello in one word.",
    height=100,
)

if st.button("Send", type="primary", disabled=not prompt.strip()):
    try:
        with st.spinner("Calling LLM…"):
            r = requests.post(
                f"{backend_url}/chat",
                json={"prompt": prompt},
                timeout=120,
            )
        r.raise_for_status()
        reply = r.json().get("reply", "")
        st.markdown("**Reply:**")
        st.write(reply)
    except requests.exceptions.ConnectionError:
        st.error("Backend not reachable. Is `docker compose up` running?")
    except requests.exceptions.HTTPError as e:
        st.error(f"HTTP {e.response.status_code}: {e.response.text}")
    except Exception as e:
        st.error(f"Errore: {e}")