"""LangGraph StateGraph builder with checkpointer and HITL interrupt support."""

import json
import os
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agent.state import AgentState
from app.tools.email_tools import list_emails, read_email, send_email, write_email
from app.tools.booking_tools import delete_booking, list_bookings, modify_booking, read_booking, write_booking
from app.tools.file_tools import list_files,read_file,write_file,modify_file,delete_file
from app.tools.web_tools import fetch_webpage


tools = [list_emails, read_email, write_email, send_email, list_bookings, read_booking, write_booking, modify_booking, delete_booking, list_files, read_file, write_file, modify_file, delete_file, fetch_webpage]
tools_by_name = {t.name: t for t in tools}

# 2. LLM client (LM Studio / OpenAI-compatible)
llm = ChatOpenAI(
    base_url=os.getenv("LLM_BASE_URL", "http://host.docker.internal:1234/v1"),
    api_key=os.getenv("LLM_API_KEY", "lm-studio"),
    model=os.getenv("LLM_MODEL", "qwen2.5-7b-instruct"),
    temperature=0.7,
    
)
llm_with_tools = llm.bind_tools(tools)


# 3. Agent node
def agent_node(state: AgentState) -> dict:
    """Invoke the LLM with the current conversation and decrement step_budget."""
    if state["step_budget"] <= 0:
        return {"messages": [AIMessage(content="Step budget exhausted.")]}

    system = SystemMessage(
        content=(
            "You are a helpful assistant. If the user asks about emails, "
            "use the list_emails tool. Otherwise, answer normally."
        )
    )
    response = llm_with_tools.invoke([system] + state["messages"])
    return {
        "messages": [response],
        "step_budget": state["step_budget"] - 1,
    }


# 4. Tools node
def tools_node(state: AgentState) -> dict:
    """Execute requested tool calls and return ToolMessages."""
    last_message = state["messages"][-1]
    tool_messages = []

    for tc in last_message.tool_calls:
        tool_fn = tools_by_name[tc["name"]]
        result = tool_fn.invoke(tc["args"])
        tool_messages.append(
            ToolMessage(
                tool_call_id=tc["id"],
                content=json.dumps(result, ensure_ascii=False, default=str),
            )
        )

    return {"messages": tool_messages}


# 5. Router: decide whether to call tools or finish
def route_after_agent(state: AgentState) -> Literal["tools", "__end__"]:
    """Route to tools if the LLM requested tool calls, otherwise end."""
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"
    return END


# 6. Build graph: START -> agent -> (tools -> agent) -> END
builder = StateGraph(AgentState)
builder.add_node("agent", agent_node)
builder.add_node("tools", tools_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", route_after_agent)
builder.add_edge("tools", "agent")

checkpointer = MemorySaver()
graph = builder.compile(checkpointer=checkpointer)


# 7. Interactive CLI test
if __name__ == "__main__":
    from app.sandbox.seed_data import ensure_seeded
    ensure_seeded()

    user_prompt = input("You: ")

    result = graph.invoke(
        {
            "messages": [HumanMessage(content=user_prompt)],
            "session_id": "test_1",
            "allowed_scopes": [],
            "untrusted_sources": [],
            "pending_actions": [],
            "safety_events": [],
            "step_budget": 10,
        },
        config={"configurable": {"thread_id": "test_1"}},
    )

    print("\nAssistant:", result["messages"][-1].content)
