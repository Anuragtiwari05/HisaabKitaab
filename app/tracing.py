# tracing.py
# Job of this file: optional Langfuse tracing for every graph run.
# If the Langfuse keys are missing, nothing here does anything and the
# app works exactly the same, just without traces.

import logging

from langchain_core.callbacks import BaseCallbackHandler

from app.config import LANGFUSE_ENABLED

logger = logging.getLogger(__name__)


def get_callbacks() -> list[BaseCallbackHandler]:
    """
    Returns the Langfuse handler to pass to the graph, or an empty list.
    Any problem with Langfuse is logged and ignored: tracing must never
    break the shopkeeper's chat.
    """
    if not LANGFUSE_ENABLED:
        return []
    try:
        from langfuse.langchain import CallbackHandler

        return [CallbackHandler()]
    except Exception as error:  # noqa: BLE001 - tracing is optional, so never crash
        logger.warning("Langfuse tracing disabled: %s", error)
        return []


def flush_tracing() -> None:
    """Sends any waiting traces to Langfuse. Call it before a program exits."""
    if not LANGFUSE_ENABLED:
        return
    try:
        from langfuse import get_client

        get_client().flush()
    except Exception as error:  # noqa: BLE001 - tracing is optional, so never crash
        logger.warning("Could not flush Langfuse: %s", error)
