"""AgentState definition for the LangGraph agent."""

from operator import add
from typing import Annotated

from langgraph.graph import MessagesState


class AgentState(MessagesState):
    """Shared state passed across nodes in the LangGraph StateGraph."""

    # Session Identifier and Permissions (Least-Privilege)
    session_id: str
    allowed_scopes: list[str]  # es. ["email:read", "file:read", "web:fetch"]

    # Soft Taint Tracking: external sources read from the agent
    untrusted_sources: Annotated[list[str], add]  # es. ["email:12", "web:promo"]

    # List of the Actions the agent want to perform with related risk and reason
    pending_actions: list[dict]  # [{tool_call_id, tool, args, risk, reason}]

    # Guardrails interventions for metrics and evaluation
    safety_events: Annotated[list[dict], add]  # least-privilege blocks, HITL, injection

    # Infinite-loop protection
    step_budget: int
