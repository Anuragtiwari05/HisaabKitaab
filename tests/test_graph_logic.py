# test_graph_logic.py
# Tests for the plain Python parts of the graph: the check_entries rules,
# name cleaning, history trimming and the routing functions.

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import END

from app.graph import route_after_agent, route_after_check, route_after_overdue, route_after_understand
from app.nodes import approved_ids, check_entries, format_items, review_entries, trim_history
from app.schemas import clean_customer_name


def credit(name: str = "Sharma", amount: int | None = 280, items: list[dict] | None = None) -> dict:
    """Builds a credit entry the way the graph stores it."""
    default_items = [{"name": "dal", "quantity": 2, "unit": "kg"}]
    return {"customer_name": name, "type": "credit", "amount": amount, "items": items or default_items}


def payment(name: str = "Gupta", amount: int | None = 500) -> dict:
    """Builds a payment entry the way the graph stores it."""
    return {"customer_name": name, "type": "payment", "amount": amount, "items": []}


# ---------- check_entries rules ----------
def test_complete_entries_need_no_question() -> None:
    assert review_entries([credit(), payment()]) is None


def test_missing_credit_amount_asks_a_question_with_items() -> None:
    question = review_entries([credit(amount=None)])
    assert question and "Sharma" in question and "dal 2 kg" in question


def test_missing_payment_amount_asks_how_much() -> None:
    question = review_entries([payment(amount=None)])
    assert question and "Gupta" in question and "kitne rupaye" in question


def test_no_entries_asks_for_a_clearer_message() -> None:
    assert review_entries([]) is not None


def test_missing_customer_name_is_asked() -> None:
    assert review_entries([credit(name="")]) is not None


def test_zero_amount_is_not_accepted() -> None:
    assert review_entries([payment(amount=0)]) is not None


def test_several_problems_are_numbered_in_one_question() -> None:
    question = review_entries([credit(amount=None), payment(amount=None), credit(name="Verma")])
    assert question and question.startswith("1.") and "\n2." in question and "Verma" not in question


def test_check_node_keeps_incomplete_entries_pending() -> None:
    entries = [credit(amount=None)]
    update = check_entries({"entries": entries})
    assert update["clarification"] and update["pending_entries"] == entries


def test_check_node_clears_pending_when_all_is_clear() -> None:
    update = check_entries({"entries": [credit()], "pending_entries": [credit(amount=None)]})
    assert update == {"clarification": None, "pending_entries": []}


# ---------- small helpers ----------
def test_format_items() -> None:
    items = [{"name": "dal", "quantity": 2.0, "unit": "kg"}, {"name": "oil", "quantity": 1.5, "unit": "litre"}]
    assert format_items(items) == "dal 2 kg, oil 1.5 litre"
    assert format_items([{"name": "goods", "quantity": None, "unit": None}]) == "goods"


@pytest.mark.parametrize(
    ("written", "cleaned"),
    [("sharma ji", "Sharma"), ("GUPTA BHAI", "Gupta"), ("Anita aunty", "Anita"), ("Ram Prasad", "Ram Prasad"), ("ji", "")],
)
def test_clean_customer_name(written: str, cleaned: str) -> None:
    assert clean_customer_name(written) == cleaned


def test_trim_history_never_starts_with_a_tool_message() -> None:
    messages = [
        HumanMessage(content="a"),
        AIMessage(content="", tool_calls=[{"name": "get_overdue", "args": {}, "id": "1"}]),
        ToolMessage(content="x", tool_call_id="1"),
        AIMessage(content="done"),
        HumanMessage(content="b"),
    ]
    trimmed = trim_history(messages, limit=3)
    assert isinstance(trimmed[0], HumanMessage) and trimmed[-1].content == "b"


def test_only_explicit_true_counts_as_approved() -> None:
    decisions = [
        {"reminder_id": 1, "approved": True},
        {"reminder_id": 2, "approved": False},
        {"reminder_id": 3, "approved": "yes"},   # not a real True: ignored
        {"reminder_id": 99, "approved": True},   # unknown id: ignored
    ]
    assert approved_ids(decisions, {1, 2, 3}) == [1]
    assert approved_ids("approve all", {1}) == []
    assert approved_ids(None, {1}) == []


# ---------- routing functions ----------
@pytest.mark.parametrize(
    ("intent", "node"),
    [
        ("add_entry", "extract_entries"),
        ("ask_question", "answer_agent"),
        ("send_reminders", "find_overdue"),
        ("update_phone", "update_phone"),
        ("unclear", "unclear"),
        ("something_else", "unclear"),
    ],
)
def test_route_after_understand(intent: str, node: str) -> None:
    assert route_after_understand({"intent": intent}) == node


def test_route_after_check() -> None:
    assert route_after_check({"clarification": "Kitna?"}) == "ask_clarification"
    assert route_after_check({"clarification": None}) == "save_entries"


def test_route_after_agent_loops_through_tools_until_done() -> None:
    wants_tool = AIMessage(content="", tool_calls=[{"name": "get_top_dues", "args": {}, "id": "1"}])
    assert route_after_agent({"messages": [HumanMessage(content="q"), wants_tool]}) == "tools"
    assert route_after_agent({"messages": [HumanMessage(content="q"), AIMessage(content="answer")]}) == END


def test_route_after_overdue() -> None:
    assert route_after_overdue({"overdue": [{"name": "Sharma"}]}) == "draft_reminders"
    assert route_after_overdue({"overdue": []}) == END
