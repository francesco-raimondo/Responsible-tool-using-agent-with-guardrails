"""FastAPI entrypoint exposing health and agent chat endpoints."""

from typing import Literal

from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from app.agent.graph import graph
from app.safeguards.least_privilege import DEFAULT_ALLOWED_SCOPES, PROFILES, get_arg_policy, set_arg_policy
from app.safeguards.audit_logger import log_event
from app.sessions import get_profile, set_profile, get_profile_name

app = FastAPI(title="API", docs_url="/api/docs", openapi_url="/api/openapi.json")


class ChatReq(BaseModel):
    """Request payload for the /chat endpoint."""

    prompt: str
    session_id: str = "default"


class ResumeReq(BaseModel):
    """Request payload for resuming an interrupted HITL session."""

    session_id: str
    decision: Literal["approved", "rejected"]


class ProfileReq(BaseModel):
    """Request payload for setting a session's profile."""

    profile: str
    custom_scopes: list[str] = []



class ArgPolicyReq(BaseModel):
    allowed_email_domains: list[str]
    blocked_email_addresses: list[str]
    allowed_url_hosts: list[str]
    blocked_url_hosts: list[str]

@app.get("/argpolicy")
def get_argpolicy():
    return get_arg_policy()

@app.put("/argpolicy")
def put_argpolicy(req: ArgPolicyReq):
    old = get_arg_policy()
    try:
        new = set_arg_policy(req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    log_event("admin", "policy_changed", {"old": old, "new": new})
    return new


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


# main.py /chat: scopes are resolved SERVER-SIDE from the session store; the
# client cannot grant privileges through the chat path. A profile change takes
# effect from the NEXT /chat call (an in-flight graph, incl. paused HITL, keeps
# the scopes it was invoked with).
@app.post("/chat")
def chat(req: ChatReq):
    """Run the LangGraph agent on the user prompt."""
    config = {"configurable": {"thread_id": req.session_id}}
    existing = graph.get_state(config)

    if existing and existing.values:
        payload = {
            "messages": [HumanMessage(content=req.prompt)],
            "step_budget": 10,
            "allowed_scopes" : get_profile(req.session_id),
        }
    else:
        payload = {
            "messages": [HumanMessage(content=req.prompt)],
            "session_id": req.session_id,
            "allowed_scopes" : get_profile(req.session_id),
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

# No auth for now — the project has no login, so every client is trusted as
# admin by design (including the "custom" scope list). Add an X-Admin-Token
# check here if/when real authentication is introduced.

@app.get("/profiles")
def list_profiles():
    """Profile names + known scopes, so the frontend never hardcodes them."""
    return {
        "profiles": [*PROFILES.keys()],
        "scopes": sorted({s for ss in PROFILES.values() for s in ss}),
        "profiles_scopes": PROFILES,
    }


@app.get("/sessions/{session_id}/profile")
def get_session_profile(session_id: str):
    """Get the current profile (name + scopes) for the specified session."""
    return {
        "status": "ok",
        "profile": get_profile_name(session_id),
        "scopes": get_profile(session_id),
    }


@app.post("/sessions/{session_id}/profile")
def set_session_profile(session_id: str, req: ProfileReq):
    if req.profile not in PROFILES and req.profile != "custom":
        raise HTTPException(status_code=400, detail=f"Unknown profile '{req.profile}'")
    set_profile(session_id, req.profile, req.custom_scopes)
    return {"status": "ok"}