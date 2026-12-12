import os
import streamlit as st

st.set_page_config(page_title="Sandbox Inspector", layout="wide")
st.title("Sandbox Inspector")

backend_url = os.getenv("BACKEND_URL", "http://backend:8000")
#st.caption(f"Backend: `{backend_url}`")
st.info("Sandbox inspector stub — will display simulated emails, files, and bookings.")
