import os
import requests
import streamlit as st

backend_url = os.getenv("BACKEND_URL", "http://backend:8000")

st.title("Frontend test")
st.write("Backend URL:", backend_url)

if st.button("Controlla /health"):
    try:
        r = requests.get(f"{backend_url}/health", timeout=5)
        st.success(f"Status {r.status_code}: {r.json()}")
    except Exception as e:
        st.error(f"Errore: {e}")