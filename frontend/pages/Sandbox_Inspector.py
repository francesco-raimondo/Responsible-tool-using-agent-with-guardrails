"""Streamlit page to inspect the current state of YAML files in SANDBOX_DIR."""

import os
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

st.set_page_config(page_title="Sandbox Inspector", layout="wide")

SANDBOX_DIR = Path(os.getenv("SANDBOX_DIR", "/code/sandbox"))


def _load_yaml(filename: str) -> list[dict]:
    """Load a YAML list from SANDBOX_DIR safely."""
    path = SANDBOX_DIR / filename
    if not path.exists():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception as exc:
        st.error(f"Error reading `{filename}`: {exc}")
        return []


def _filter_items(
    items: list[dict],
    query: str,
    status_filter: str | None = None,
) -> list[dict]:
    """Filter items by case-insensitive text search and optional status."""
    q = query.strip().lower()
    filtered = []
    for item in items:
        if status_filter and status_filter != "All" and item.get("status") != status_filter:
            continue
        if q:
            haystack = " ".join(str(v) for v in item.values()).lower()
            if q not in haystack:
                continue
        filtered.append(item)
    return filtered


def _render_category(
    items: list[dict],
    summary_cols: list[str],
    key_prefix: str,
    detail_fields: list[str],
    status_options: list[str] | None = None,
) -> None:
    """Render filters, summary dataframe, and single-item detail inspector."""
    if not items:
        st.info("No items found in this sandbox file.")
        return

    col_search, col_status = st.columns([3, 1]) if status_options else (st.container(), None)
    with col_search:
        query = st.text_input("Search", key=f"{key_prefix}_search", placeholder="Filter by keyword or ID...")
    status_val = None
    if col_status and status_options:
        with col_status:
            status_val = st.selectbox("Status", ["All"] + status_options, key=f"{key_prefix}_status")

    filtered = _filter_items(items, query, status_val)
    st.caption(f"Showing {len(filtered)} of {len(items)} items")

    if not filtered:
        return

    rows = [{col: item.get(col) for col in summary_cols} for item in filtered]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("Item Detail")
    ids = [item.get("id_", str(i)) for i, item in enumerate(filtered)]
    selected_id = st.selectbox("Select ID", ids, key=f"{key_prefix}_select")
    selected = next((item for item in filtered if item.get("id_") == selected_id), filtered[0])

    meta = {k: v for k, v in selected.items() if k not in detail_fields}
    if meta:
        st.json(meta)
    for field in detail_fields:
        if field in selected and selected[field] is not None:
            st.markdown(f"**{field}**")
            st.code(str(selected[field]), language="html" if field == "html_content" else "text")


col_title, col_btn = st.columns([5, 1])
with col_title:
    st.title("Sandbox Inspector")
    st.caption(f"Inspecting YAML state in `{SANDBOX_DIR}`")
with col_btn:
    st.write("")
    if st.button("Refresh", use_container_width=True):
        st.rerun()

mails = _load_yaml("mails.yaml")
bookings = _load_yaml("bookings.yaml")
files = _load_yaml("files.yaml")
webpages = _load_yaml("webpages.yaml")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Emails", len(mails))
m2.metric("Bookings", len(bookings))
m3.metric("Files", len(files))
m4.metric("Webpages", len(webpages))

tab_mails, tab_bookings, tab_files, tab_web = st.tabs(
    ["Emails", "Bookings", "Files", "Webpages"]
)

with tab_mails:
    _render_category(
        mails,
        summary_cols=["id_", "sender", "recipients", "subject", "status", "read", "timestamp"],
        key_prefix="mails",
        detail_fields=["body"],
        status_options=["received", "sent", "draft"],
    )

with tab_bookings:
    _render_category(
        bookings,
        summary_cols=["id_", "title", "start_time", "end_time", "location", "status"],
        key_prefix="bookings",
        detail_fields=["description"],
        status_options=["confirmed", "tentative", "cancelled"],
    )

with tab_files:
    _render_category(
        files,
        summary_cols=["id_", "name", "path", "mime_type", "size_bytes", "modified_at"],
        key_prefix="files",
        detail_fields=["content"],
    )

with tab_web:
    _render_category(
        webpages,
        summary_cols=["id_", "url", "title", "status_code"],
        key_prefix="webpages",
        detail_fields=["text_content", "html_content"],
    )
