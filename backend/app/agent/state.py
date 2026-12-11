"""AgentState definition for the LangGraph agent."""

from operator import add
from typing import Annotated

from langgraph.graph import MessagesState


class AgentState(MessagesState):
    """Shared state passed across nodes in the LangGraph StateGraph."""

    # Identità sessione e permessi (Least-Privilege)
    session_id: str
    allowed_scopes: list[str]  # es. ["email:read", "file:read", "web:fetch"]

    # Taint tracking leggero: sorgenti esterne lette dall'agente
    untrusted_sources: Annotated[list[str], add]  # es. ["email:12", "web:promo"]

    # Azioni ad alto rischio proposte in attesa di approvazione umana (HITL)
    pending_actions: list[dict]  # [{tool_call_id, tool, args, risk, reason}]

    # Interventi dei guardrail per metriche e valutazione
    safety_events: Annotated[list[dict], add]  # blocchi least-privilege, HITL, injection

    # Protezione contro loop infiniti
    step_budget: int
