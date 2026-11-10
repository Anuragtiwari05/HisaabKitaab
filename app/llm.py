# llm.py
# Job of this file: create the Gemini model once and share it, plus two
# helpers: one to read the text out of a model reply safely, and one to
# get structured (Pydantic) output.

from functools import lru_cache
from typing import TypeVar

from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from app.config import CHAT_MODEL, GEMINI_API_KEY

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@lru_cache(maxsize=1)
def get_llm() -> ChatGoogleGenerativeAI:
    """
    Creates the Gemini chat model the first time it is needed, then reuses it.
    No temperature is set: this model ignores it.
    """
    return ChatGoogleGenerativeAI(
        model=CHAT_MODEL,
        google_api_key=GEMINI_API_KEY,
        timeout=60,
        max_retries=3,
    )


def message_text(message: BaseMessage) -> str:
    """
    Gets the plain text out of a model reply.
    Gemini sometimes returns a list of content parts instead of a string,
    so we join the text parts and ignore everything else.
    """
    content = message.content
    if isinstance(content, str):
        return content.strip()
    parts = []
    for part in content:
        if isinstance(part, str):
            parts.append(part)
        elif isinstance(part, dict) and part.get("type") == "text":
            parts.append(part.get("text", ""))
    return "".join(parts).strip()


def is_rate_limit_error(error: Exception) -> bool:
    """True if Gemini refused because we sent too many requests (free tier limit)."""
    return "RESOURCE_EXHAUSTED" in str(error) or "429" in type(error).__name__


def ask_structured(schema: type[SchemaT], system_prompt: str, user_prompt: str) -> SchemaT | None:
    """
    Asks the model to answer in the shape of a Pydantic class.
    Returns None if the model gave nothing usable, so callers can fall back.
    """
    model = get_llm().with_structured_output(schema)
    result = model.invoke([("system", system_prompt), ("human", user_prompt)])
    return result if isinstance(result, schema) else None
