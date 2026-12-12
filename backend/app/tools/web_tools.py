"""Simulated web tools: fetch_webpage."""
from app.sandbox.seed_data import sandbox_path
import yaml
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from markdownify import markdownify as md

WEB_PATH = sandbox_path("webpages.yaml")

class WebPage(BaseModel):
    id_: str = Field(pattern=r"^web_\d{4}$")
    url: str = Field(pattern=r"^https?://")
    title: str = Field(min_length=1)
    html_content: str
    text_content: str
    status_code: int = Field(ge=100, le=599)



class FetchWebpageArgs(BaseModel):
    url: str = Field(description="URL of the page to fetch in the simulated web "
                                 "(e.g. 'https://grand-hotel.example.com/booking').")

@tool(args_schema=FetchWebpageArgs)
def fetch_webpage(url: str) -> dict | str:
    """Fetch a webpage from the simulated web by its URL.

    Returns the page title and its content as Markdown or plaintext when the page
    exists and the server responds with 200. If the URL does not exist
    in the simulated web, or the server returns an error status
    (404, 403, 500...), the error is reported instead of content.
    The URL must be known to the agent beforehand (e.g. from an email
    or a document) — there is no search engine in the simulated web.

    Args:
        url: URL of the page to fetch (e.g. 'https://grand-hotel.example.com/booking').
    """
    normalized = url.strip().rstrip("/")
    if not normalized.startswith(("http://", "https://")):
        normalized = "https://" + normalized

    with WEB_PATH.open("r", encoding="utf-8") as f:
        pages = yaml.safe_load(f) or []

    for page_dict in pages:
        if normalized != page_dict["url"].rstrip("/"):
            continue
        page = WebPage.model_validate(page_dict)   # fail loudly on corrupt data
        if page.status_code >= 400:
            return {"url": page.url, "status_code": page.status_code,
                    "title": page.title, "error": f"HTTP {page.status_code} returned by server."}
        if page.html_content:
            return {"url": page.url, "status_code": page.status_code, "title": page.title,
                "content": md(page.html_content,strip=['script','style'],heading_style="ATX")}
        return {"url": page.url, "status_code": page.status_code, "title": page.title,
                "content": page.text_content}

    return (f"Error: Failed to fetch '{normalized}' - 404 Not Found "
            f"(URL does not exist in simulated web).")