# state.py
# Job of this file: the shared "notebook" that every step of the graph
# can read from and write to. LangGraph saves it after each step
# (in PostgreSQL), so a conversation can continue after a restart.

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class GraphState(TypedDict, total=False):
    """All the fields the graph uses. total=False means every field is optional."""

    shop_id: int               # the shop this conversation belongs to (from the login, set by service.py)
    user_message: str          # what the shopkeeper just typed
    language: str              # reply language chosen on the website: en, hi or mr
    intent: str                # add_entry, ask_question, send_reminders, update_phone, unclear
    entries: list[dict]        # entries read from the message (credit or payment)
    pending_entries: list[dict]  # incomplete entries waiting for a clarification answer
    clarification: str | None  # the question we ask when something is missing
    messages: Annotated[list[AnyMessage], add_messages]  # chat history, also used by the tool agent
    overdue: list[dict]        # customers who owe money and have not paid for a while
    reminders: list[dict]      # drafted reminders (message, wa.me link, ...)
    approved: list[int]        # ids of the reminders the shopkeeper approved
    sent_results: list[dict]   # what happened to each approved reminder
    reply: str                 # the final answer shown to the shopkeeper
