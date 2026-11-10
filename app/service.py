# service.py
# Job of this file: the simple front door to the graph.
# main.py (terminal) and api.py (website) both call chat() and resume(),
# so they behave exactly the same. It also creates the PostgreSQL
# checkpointer, which saves the graph state under a thread_id.

import logging
from functools import lru_cache

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import DATABASE_URL
from app.graph import build_graph
from app.i18n import DEFAULT_LANGUAGE, clean_language, t
from app.tracing import get_callbacks

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_pool() -> ConnectionPool:
    """
    One shared set of database connections for the checkpointer.
    check_connection replaces connections that Neon closed while idle.
    """
    return ConnectionPool(
        conninfo=DATABASE_URL,
        max_size=5,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        check=ConnectionPool.check_connection,
        open=True,
    )


@lru_cache(maxsize=1)
def get_graph() -> CompiledStateGraph:
    """Builds the graph once, with the PostgreSQL checkpointer (setup runs once)."""
    checkpointer = PostgresSaver(_get_pool())
    checkpointer.setup()  # creates the checkpoint tables if they are missing
    return build_graph(checkpointer)


def close_graph() -> None:
    """Closes the database connections. Call it when the program stops."""
    if _get_pool.cache_info().currsize:
        _get_pool().close()


def _config(thread_id: str) -> RunnableConfig:
    """Settings for one run: which conversation (thread) and which tracing."""
    return {
        "configurable": {"thread_id": thread_id},
        "callbacks": get_callbacks(),
        "metadata": {"langfuse_session_id": thread_id},
    }


def pending_approval(thread_id: str) -> dict | None:
    """Returns the drafts waiting for approval in this thread, or None."""
    snapshot = get_graph().get_state({"configurable": {"thread_id": thread_id}})
    for task in snapshot.tasks:
        for interrupt in task.interrupts:
            return interrupt.value
    return None


def _build_result(final_state: dict, thread_id: str, language: str) -> dict:
    """
    Packs the outcome of a run into one dict:
    reply (text), approval (drafts if the graph paused, else None),
    sent_results (what happened to approved reminders).
    """
    approval = pending_approval(thread_id)
    reply = final_state.get("reply") or ""
    if approval:
        count = len(approval["reminders"])
        intro = t("approval_intro", language, count=count)
        reply = f"{intro}\n\n{reply}".strip()
    return {
        "reply": reply,
        "approval": approval,
        "sent_results": final_state.get("sent_results") or [],
    }


def chat(message: str, thread_id: str, language: str = DEFAULT_LANGUAGE) -> dict:
    """
    Sends one shopkeeper message through the graph and returns the result.
    `language` (en, hi or mr) is the language the replies are written in.
    If reminders are still waiting for approval, we remind the shopkeeper
    instead of starting a new run.
    """
    language = clean_language(language)
    approval = pending_approval(thread_id)
    if approval:
        return {"reply": t("approval_waiting", language), "approval": approval, "sent_results": []}
    final_state = get_graph().invoke({"user_message": message, "language": language}, _config(thread_id))
    return _build_result(final_state, thread_id, language)


def resume(thread_id: str, decisions: list[dict], language: str = DEFAULT_LANGUAGE) -> dict:
    """
    Continues a paused graph with the shopkeeper's decisions, a list like
    [{"reminder_id": 3, "approved": True}, ...].
    Raises ValueError if nothing is waiting for approval.
    """
    if pending_approval(thread_id) is None:
        raise ValueError("No reminders are waiting for approval in this conversation.")
    final_state = get_graph().invoke(Command(resume=decisions), _config(thread_id))
    return _build_result(final_state, thread_id, clean_language(language))
