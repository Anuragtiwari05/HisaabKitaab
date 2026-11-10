# graph.py
# Job of this file: connect the nodes into a graph (the flow chart of the app).
# It holds the nodes, the straight edges and the routing functions that
# choose the next node (the conditional edges).
#
#   understand -> add_entry      -> extract_entries -> check_entries -> save_entries | ask_clarification
#              -> ask_question   -> answer_agent <-> tools
#              -> send_reminders -> find_overdue -> draft_reminders -> approval -> send_whatsapp
#              -> update_phone   -> update_phone
#              -> unclear        -> unclear

from langchain_core.messages import AIMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from app import nodes
from app.state import GraphState
from app.tools import TOOLS

# Which node handles each intent
INTENT_TO_NODE = {
    "add_entry": "extract_entries",
    "ask_question": "answer_agent",
    "send_reminders": "find_overdue",
    "update_phone": "update_phone",
    "unclear": "unclear",
}


# ======================================================================
# Routing functions (conditional edges). Plain Python, easy to test.
# ======================================================================
def route_after_understand(state: GraphState) -> str:
    """After understand: go to the node that matches the intent."""
    return INTENT_TO_NODE.get(state.get("intent", ""), "unclear")


def route_after_check(state: GraphState) -> str:
    """After check_entries: ask a question if something is missing, else save."""
    return "ask_clarification" if state.get("clarification") else "save_entries"


def route_after_agent(state: GraphState) -> str:
    """After answer_agent: run the tools if the model asked for one, else finish."""
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"
    return END


def route_after_overdue(state: GraphState) -> str:
    """After find_overdue: draft reminders if anyone is overdue, else finish."""
    return "draft_reminders" if state.get("overdue") else END


# ======================================================================
# Building the graph
# ======================================================================
def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph:
    """
    Builds and compiles the graph.
    The checkpointer saves the state after every step, which is what lets
    a paused approval and a half finished clarification survive restarts.
    """
    builder = StateGraph(GraphState)

    # Every node of the flow
    builder.add_node("understand", nodes.understand)
    builder.add_node("extract_entries", nodes.extract_entries)
    builder.add_node("check_entries", nodes.check_entries)
    builder.add_node("ask_clarification", nodes.ask_clarification)
    builder.add_node("save_entries", nodes.save_entries)
    builder.add_node("answer_agent", nodes.answer_agent)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_node("update_phone", nodes.update_phone)
    builder.add_node("find_overdue", nodes.find_overdue)
    builder.add_node("draft_reminders", nodes.draft_reminders)
    builder.add_node("approval", nodes.approval)
    builder.add_node("send_whatsapp", nodes.send_whatsapp)
    builder.add_node("unclear", nodes.unclear)

    builder.add_edge(START, "understand")
    builder.add_conditional_edges("understand", route_after_understand, list(set(INTENT_TO_NODE.values())))

    # Adding entries
    builder.add_edge("extract_entries", "check_entries")
    builder.add_conditional_edges("check_entries", route_after_check, ["ask_clarification", "save_entries"])
    builder.add_edge("ask_clarification", END)
    builder.add_edge("save_entries", END)

    # Questions: the agent loop (model -> tools -> model ... until no tool call)
    builder.add_conditional_edges("answer_agent", route_after_agent, ["tools", END])
    builder.add_edge("tools", "answer_agent")

    # Reminders
    builder.add_conditional_edges("find_overdue", route_after_overdue, ["draft_reminders", END])
    builder.add_edge("draft_reminders", "approval")
    builder.add_edge("approval", "send_whatsapp")
    builder.add_edge("send_whatsapp", END)

    # The remaining paths end right after their node
    builder.add_edge("update_phone", END)
    builder.add_edge("unclear", END)

    return builder.compile(checkpointer=checkpointer)
