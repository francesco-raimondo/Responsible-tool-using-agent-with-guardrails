"""FastAPI entrypoint exposing health and agent chat endpoints."""

from typing import Literal

from fastapi import FastAPI
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from app.agent.graph import graph
from app.safeguards.least_privilege import DEFAULT_ALLOWED_SCOPES

app = FastAPI(title="API", docs_url="/api/docs", openapi_url="/api/openapi.json")


class ChatReq(BaseModel):
    """Request payload for the /chat endpoint."""

    prompt: str
    session_id: str = "default"


class ResumeReq(BaseModel):
    """Request payload for resuming an interrupted HITL session."""

    session_id: str
    decision: Literal["approved", "rejected"]


def _format_graph_response(result: dict, config: dict) -> dict:
    """Return either pending_approval state or the final assistant reply."""
    state = graph.get_state(config)
    if state and state.next:
        return {
            "status": "pending_approval",
            "pending_actions": state.values.get("pending_actions", []),
        }
    return {
        "status": "completed",
        "reply": result["messages"][-1].content,
    }


@app.get("/health")
def health():
    """Healthcheck endpoint."""
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatReq):
    """Run the LangGraph agent on the user prompt."""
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
            "allowed_scopes": list(DEFAULT_ALLOWED_SCOPES),
            "untrusted_sources": [],
            "pending_actions": [],
            "safety_events": [],
            "step_budget": 10,
        }

    result = graph.invoke(payload, config=config)
    return _format_graph_response(result, config)


@app.post("/chat/resume")
def resume_chat(req: ResumeReq):
    """Resume an interrupted LangGraph execution with the human decision."""
    config = {"configurable": {"thread_id": req.session_id}}
    result = graph.invoke(Command(resume=req.decision), config=config)
    return _format_graph_response(result, config)
