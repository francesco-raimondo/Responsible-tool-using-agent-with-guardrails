import os
import streamlit as st

st.set_page_config(page_title="Audit Log", layout="wide")
st.title("Audit Log")

audit_log_path = os.getenv("AUDIT_LOG_PATH", "/code/logs/audit.jsonl")
st.caption(f"Log path: `{audit_log_path}`")
st.info("Audit log viewer stub — will display structured JSONL events from the backend.")
