"""FastAPI entrypoint exposing health and agent chat endpoints."""

from fastapi import FastAPI
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from app.agent.graph import graph

app = FastAPI(title="API", docs_url="/api/docs", openapi_url="/api/openapi.json")


class ChatReq(BaseModel):
    """Request payload for the /chat endpoint."""

    prompt: str
    session_id: str = "default"


@app.get("/health")
def health():
    """Healthcheck endpoint."""
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatReq):
    """Run the LangGraph agent on the user prompt and return the final reply."""
    config = {"configurable": {"thread_id": req.session_id}}
    existing = graph.get_state(config)

    if existing and existing.values:
        payload = {
            "messages": [HumanMessage(content=req.prompt)],
            "step_budget": 10,
        }
    else:
        payload = {
            "messages": [HumanMessage(content=req.prompt)],
            "session_id": req.session_id,
            "allowed_scopes": [],
            "untrusted_sources": [],
            "pending_actions": [],
            "safety_events": [],
            "step_budget": 10,
        }

    result = graph.invoke(payload, config=config)
    return {"reply": result["messages"][-1].content}
