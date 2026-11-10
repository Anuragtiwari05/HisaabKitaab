# nodes.py
# Job of this file: every step (node) of the graph.
# A node is a function that reads the state and returns the fields to change.
# Steps that need language skills use Gemini; the rest are plain Python,
# especially anything that touches money.

import logging

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt

from app import database as db
from app.config import OVERDUE_DAYS, SHOP_NAME
from app.formatting import days_since, format_rupees
from app.llm import ask_structured, get_llm, message_text
from app.prices import compute_total
from app.schemas import (
    Entry,
    ExtractedEntries,
    PhoneUpdate,
    Understanding,
    clean_customer_name,
)
from app.state import GraphState
from app.tools import TOOLS
from app.whatsapp import (
    build_wa_link,
    cloud_api_configured,
    is_sending_time,
    is_valid_stored_number,
    normalize_phone,
    send_template_message,
)

logger = logging.getLogger(__name__)

NO_REMINDERS_REPLY = "No pending reminders today"
HISTORY_LIMIT = 12  # how many recent messages the answer agent sees


# ======================================================================
# Small helpers
# ======================================================================
def _reply(text: str) -> dict:
    """Final answer for the shopkeeper. Also saved in the chat history."""
    return {"reply": text, "messages": [AIMessage(content=text)]}


def _quantity_text(quantity: float | None) -> str:
    """Writes 2.0 as '2' and 1.5 as '1.5'."""
    if quantity is None:
        return ""
    return str(int(quantity)) if float(quantity).is_integer() else str(quantity)


def format_items(items: list[dict]) -> str:
    """Turns item dicts into text for the ledger, e.g. 'dal 2 kg, oil 1 litre'."""
    parts = []
    for item in items:
        pieces = [item["name"], _quantity_text(item.get("quantity")), item.get("unit") or ""]
        parts.append(" ".join(piece for piece in pieces if piece))
    return ", ".join(parts)


def recent_chat_text(messages: list[BaseMessage] | None, limit: int = 4) -> str:
    """The last few chat messages as plain text, to give the AI some context."""
    lines = []
    for message in (messages or [])[-limit:]:
        if isinstance(message, HumanMessage):
            lines.append(f"Shopkeeper: {message.content}")
        elif isinstance(message, AIMessage) and message_text(message):
            lines.append(f"Assistant: {message_text(message)}")
    return "\n".join(lines) or "none"


def trim_history(messages: list[BaseMessage], limit: int = HISTORY_LIMIT) -> list[BaseMessage]:
    """
    Keeps only the last `limit` messages, but never starts in the middle of a
    tool call (the model needs a tool result right after its tool request).
    So the window always begins at a shopkeeper (human) message.
    """
    window = messages[-limit:]
    while window and not isinstance(window[0], HumanMessage):
        window = window[1:]
    return window


# ======================================================================
# 1. understand
# ======================================================================
UNDERSTAND_SYSTEM = """You help the owner of a small kirana shop in India who keeps an udhaar (credit) ledger.
The owner writes in Hinglish (Hindi in English letters), often with spelling mistakes.
Decide what the owner wants:
- add_entry: tells you about udhaar given ("Sharma ji ko 2 kg dal udhaar") or money received ("Gupta ne 500 diye").
- ask_question: asks about balances, who owes the most, someone's history, or who is overdue.
- send_reminders: wants payment reminders sent to customers ("reminders bhejo", "jinka baaki hai unko message karo").
- update_phone: wants to save or change a customer's phone number.
- unclear: greetings, jokes or anything too vague to act on.
If there are pending incomplete entries and the new message answers our last question
(for example it gives the missing amount), set is_clarification_answer to true and intent to add_entry."""


def understand(state: GraphState) -> dict:
    """
    Step 1: works out what the shopkeeper wants (intent).
    Also clears the leftovers of the previous turn, because the saved
    state remembers everything from the last message.
    """
    message = state["user_message"]
    pending = state.get("pending_entries") or []
    prompt = (
        f"Recent chat:\n{recent_chat_text(state.get('messages'))}\n\n"
        f"Our last clarification question: {state.get('clarification') or 'none'}\n"
        f"Pending incomplete entries: {pending or 'none'}\n\n"
        f"New message from the owner: {message}"
    )
    result = ask_structured(Understanding, UNDERSTAND_SYSTEM, prompt)
    intent = result.intent if result else "unclear"
    is_answer = bool(result and result.is_clarification_answer and pending)
    logger.info("Understood intent=%s clarification_answer=%s", intent, is_answer)

    update = {
        "intent": intent,
        "entries": [],
        "clarification": None,
        "overdue": [],
        "reminders": [],
        "approved": [],
        "sent_results": [],
        "reply": "",
        "messages": [HumanMessage(content=message)],
    }
    # A fresh entry message means the old unfinished entries are dropped
    if intent == "add_entry" and not is_answer:
        update["pending_entries"] = []
    return update


# ======================================================================
# 2. extract_entries
# ======================================================================
EXTRACT_SYSTEM = """You turn messy Hinglish notes of a kirana shop owner into ledger entries.
Rules:
- One entry per customer and type. A message can contain many entries.
- type is "credit" when the customer took goods on udhaar (udhaar, likh do, le gaye, liya, baaki).
  type is "payment" when the customer paid money (diye, de gaye, jama, mila, paid).
- customer_name is the name only. Drop ji, bhai, bhaiya, aunty, sahab.
- items: simple English item names with quantity and unit (kg, g, litre, ml, piece, dozen, packet).
- amount: whole rupees, ONLY when the owner clearly said an amount for that entry.
  Never calculate or guess an amount from item prices. If not said, leave it null.
- phone: only if a phone number is written in the message.
- Fix spelling mistakes in names and items, but never invent entries."""


def fill_amount_from_prices(entry: Entry) -> Entry:
    """
    If a credit has no amount, try to work it out from the price list.
    If any item is unknown or has no quantity, the amount stays unknown.
    """
    if entry.amount is not None or entry.type != "credit" or not entry.items:
        return entry
    total = compute_total((item.name, item.quantity, item.unit) for item in entry.items)
    if total is None:
        return entry
    return entry.model_copy(update={"amount": total, "amount_from_price_list": True})


def extract_entries(state: GraphState) -> dict:
    """
    Step 2: reads the message and fills in the entry form (customer, type,
    items, amount, phone). If entries were waiting for an answer, the AI gets
    them too and returns the full corrected list.
    """
    pending = state.get("pending_entries") or []
    prompt = f"Owner's message: {state['user_message']}"
    if pending:
        prompt = (
            f"Earlier incomplete entries: {pending}\n"
            f"Our question was: {state.get('clarification')}\n"
            f"The owner's answer: {state['user_message']}\n"
            "Return the complete list of entries with the missing details filled in."
        )
    result = ask_structured(ExtractedEntries, EXTRACT_SYSTEM, prompt)
    extracted = result.entries if result else []
    entries = [fill_amount_from_prices(Entry(**e.model_dump())) for e in extracted]
    return {"entries": [entry.model_dump() for entry in entries]}


# ======================================================================
# 3. check_entries (plain Python, no AI)
# ======================================================================
def review_entries(entries: list[dict]) -> str | None:
    """
    Looks for missing or unclear details. Returns a question for the
    shopkeeper, or None when everything is clear. We never guess money.
    """
    if not entries:
        return (
            "Mujhe entry samajh nahi aayi. Aise likhiye: "
            "'Sharma ji ko 2 kg dal udhaar' ya 'Gupta ne 500 diye'."
        )
    questions = []
    for entry in entries:
        name = entry.get("customer_name") or ""
        amount = entry.get("amount")
        items = format_items(entry.get("items") or [])
        if not name:
            questions.append(f"Ye kis customer ka hai: {items or 'payment'}?")
        elif amount is None:
            if entry["type"] == "payment":
                questions.append(f"{name} ne kitne rupaye diye?")
            else:
                questions.append(f"{name} ke {items or 'saaman'} ka amount kitna hai?")
        elif amount <= 0:
            questions.append(f"{name} ka amount 0 se zyada hona chahiye. Sahi amount kitna hai?")
    if not questions:
        return None
    if len(questions) == 1:
        return questions[0]
    return "\n".join(f"{number}. {question}" for number, question in enumerate(questions, 1))


def check_entries(state: GraphState) -> dict:
    """
    Step 3: if something is missing, set the question and keep the
    entries in pending_entries so the next message can complete them.
    """
    entries = state.get("entries") or []
    question = review_entries(entries)
    if question:
        return {"clarification": question, "pending_entries": entries if entries else []}
    return {"clarification": None, "pending_entries": []}


# ======================================================================
# 4. ask_clarification
# ======================================================================
def ask_clarification(state: GraphState) -> dict:
    """Step 4: the clarification question becomes the reply."""
    return _reply(state["clarification"])


# ======================================================================
# 5. save_entries (plain Python, no AI)
# ======================================================================
def _save_one_entry(entry: dict) -> str:
    """Saves one entry in the database and returns one reply line for it."""
    name = entry["customer_name"]
    phone = normalize_phone(entry.get("phone"))
    customer = db.find_customer(name)
    is_new = customer is None
    if is_new:
        customer = db.add_customer(name, phone)
    elif phone and not customer["phone"]:
        db.update_phone(customer["id"], phone)

    db.add_transaction(customer["id"], entry["type"], entry["amount"], format_items(entry.get("items") or []))
    balance = db.get_customer_summary(name)["balance"]

    amount = format_rupees(entry["amount"])
    kind = "udhaar likha" if entry["type"] == "credit" else "payment jama kiya"
    line = f"- **{customer['name']}**{' (naya customer)' if is_new else ''}: {amount} {kind}."
    if entry.get("amount_from_price_list"):
        line += " (Amount price list se nikala hai.)"
    if balance > 0:
        line += f" Ab baaki: **{format_rupees(balance)}**."
    elif balance == 0:
        line += " Ab kuch baaki nahi."
    else:
        line += f" Ye {format_rupees(-balance)} advance hai."
    if entry.get("phone") and not phone:
        line += " (Phone number sahi nahi tha, isliye save nahi kiya.)"
    return line


def save_entries(state: GraphState) -> dict:
    """Step 5: saves every entry and replies with the updated balances."""
    lines = [_save_one_entry(entry) for entry in state["entries"]]
    return _reply("Likh liya:\n" + "\n".join(lines))


# ======================================================================
# 6. answer_agent (the tools come from tools.py, run by the tools node)
# ======================================================================
AGENT_SYSTEM = """You are HisaabKitaab, the ledger assistant of the shop "{shop}".
Answer the owner's question in short, simple Hinglish.
Always use the tools to get balances, dues, history and overdue customers. Never invent
names or amounts. If a customer is not found, say so and mention similar names if the tool gave any.
Write money like Rs. 1,240. Use **bold** for names and amounts, and short lists when there are many items."""


def answer_agent(state: GraphState) -> dict:
    """
    Step 6: the model decides to call a tool or to answer.
    If it calls a tool, the graph runs it and comes back here.
    When it answers without a tool call, that text is the final reply.
    """
    window = trim_history(state["messages"])
    model = get_llm().bind_tools(TOOLS)
    response = model.invoke([SystemMessage(content=AGENT_SYSTEM.format(shop=SHOP_NAME))] + window)
    update: dict = {"messages": [response]}
    if not response.tool_calls:
        update["reply"] = message_text(response) or "Maaf kijiye, mujhe iska jawab nahi mila."
    return update


# ======================================================================
# 7. update_phone
# ======================================================================
PHONE_SYSTEM = """The owner of a kirana shop wants to save a customer's phone number.
Return the customer name (without ji, bhai etc.) and the phone number exactly as written."""


def update_phone(state: GraphState) -> dict:
    """Step 7: validates and saves a customer's phone number."""
    result = ask_structured(PhoneUpdate, PHONE_SYSTEM, state["user_message"])
    if result is None:
        return _reply("Customer ka naam aur phone number saath likhiye, jaise: 'Sharma ka number 9876543210'.")
    phone = normalize_phone(result.phone)
    if phone is None:
        return _reply(
            f"'{result.phone}' sahi number nahi hai. 10 digit ka number likhiye jo 6, 7, 8 ya 9 se shuru ho."
        )
    customer = db.find_customer(clean_customer_name(result.customer_name))
    if customer is None:
        return _reply(
            f"'{result.customer_name}' naam ka customer nahi mila. Naam check kijiye, "
            "ya pehle unka udhaar number ke saath likhiye."
        )
    db.update_phone(customer["id"], phone)
    return _reply(f"**{customer['name']}** ka number save ho gaya: {phone}.")


# ======================================================================
# 8. find_overdue (plain Python, no AI)
# ======================================================================
def find_overdue(state: GraphState) -> dict:
    """Step 8: finds customers who owe money and have not paid for OVERDUE_DAYS."""
    customers = db.get_overdue_customers(OVERDUE_DAYS)
    overdue = [
        {
            "id": c["id"],
            "name": c["name"],
            "phone": c["phone"],
            "balance": c["balance"],
            "days_overdue": days_since(c["last_payment"] or c["first_credit"]),
        }
        for c in customers
    ]
    if not overdue:
        return {"overdue": [], **_reply(NO_REMINDERS_REPLY)}
    return {"overdue": overdue}


# ======================================================================
# 9. draft_reminders
# ======================================================================
REMINDER_SYSTEM = """You write WhatsApp payment reminders for a small kirana shop in India.
Write in Hinglish (Hindi in English letters), 2 to 3 short lines.
Be warm, polite and respectful. Greet the customer by name with "ji".
Mention the shop name and the exact pending amount, and thank them.
Never be rude, never threaten, no emojis. Output only the message text."""


def _fallback_reminder(name: str, amount: int) -> str:
    """A fixed polite message, used only if the model returns nothing."""
    return (
        f"Namaste {name} ji, {SHOP_NAME} se yaad dila rahe hain ki aapka {format_rupees(amount)} "
        "baaki hai. Jab suvidha ho tab de dijiye. Dhanyavaad!"
    )


def draft_reminders(state: GraphState) -> dict:
    """
    Step 9: writes one polite message per customer, saves it as a draft
    and builds a wa.me link. Customers without a valid phone are skipped.
    """
    # normalize_phone also accepts older numbers saved without the 91 prefix
    with_phone = [{**c, "phone": normalize_phone(c["phone"])} for c in state["overdue"] if normalize_phone(c["phone"])]
    skipped = [c["name"] for c in state["overdue"] if not normalize_phone(c["phone"])]

    prompts = [
        [
            SystemMessage(content=REMINDER_SYSTEM),
            HumanMessage(
                content=(
                    f"Shop: {SHOP_NAME}\nCustomer: {c['name']}\nPending amount: {format_rupees(c['balance'])}\n"
                    f"Days since last payment: {c['days_overdue']}"
                )
            ),
        ]
        for c in with_phone
    ]
    replies = get_llm().batch(prompts) if prompts else []

    reminders = []
    for customer, response in zip(with_phone, replies):
        text = message_text(response) or _fallback_reminder(customer["name"], customer["balance"])
        reminders.append(
            {
                "reminder_id": db.add_reminder(customer["id"], text),
                "customer_id": customer["id"],
                "customer_name": customer["name"],
                "phone": customer["phone"],
                "amount": customer["balance"],
                "days_overdue": customer["days_overdue"],
                "message": text,
                "link": build_wa_link(customer["phone"], text),
            }
        )

    note = ""
    if skipped:
        note = f"Inka phone number nahi hai ya sahi nahi hai, isliye reminder nahi bana: {', '.join(skipped)}."
    return {"reminders": reminders, "reply": note}


# ======================================================================
# 10. approval (human in the loop)
# ======================================================================
def approved_ids(decisions: object, valid_ids: set[int]) -> list[int]:
    """
    Reads the shopkeeper's decisions: a list like
    [{"reminder_id": 3, "approved": true}, ...].
    Anything missing or unclear counts as NOT approved (safe default).
    """
    if not isinstance(decisions, list):
        return []
    chosen = []
    for decision in decisions:
        if isinstance(decision, dict) and decision.get("approved") is True:
            reminder_id = decision.get("reminder_id")
            if reminder_id in valid_ids:
                chosen.append(reminder_id)
    return chosen


def approval(state: GraphState) -> dict:
    """
    Step 10: pauses the graph and shows the drafts to the shopkeeper.
    interrupt() stops here and saves everything. When the shopkeeper decides,
    the graph is resumed with Command(resume=decisions) and interrupt()
    returns those decisions. Nothing is saved before the pause, because
    this function runs again from the top when the graph resumes.
    """
    reminders = state.get("reminders") or []
    if not reminders:
        return {"approved": []}

    drafts = [
        {key: r[key] for key in ("reminder_id", "customer_name", "amount", "days_overdue", "message")}
        for r in reminders
    ]
    decisions = interrupt({"type": "approval", "reminders": drafts})

    chosen = approved_ids(decisions, {r["reminder_id"] for r in reminders})
    for reminder in reminders:
        status = "approved" if reminder["reminder_id"] in chosen else "rejected"
        db.update_reminder_status(reminder["reminder_id"], status)
    return {"approved": chosen}


# ======================================================================
# 11. send_whatsapp
# ======================================================================
def _result(reminder: dict, status: str, detail: str, link: str | None = None) -> dict:
    """One line of the send report that the API and the screen show."""
    return {
        "reminder_id": reminder["reminder_id"],
        "customer_name": reminder["customer_name"],
        "status": status,
        "detail": detail,
        "link": link,
    }


def _send_one(reminder: dict) -> dict:
    """Handles one APPROVED reminder: sends it, or gives a wa.me link."""
    if not is_valid_stored_number(reminder["phone"]):
        db.update_reminder_status(reminder["reminder_id"], "failed")
        return _result(reminder, "failed", "Phone number sahi nahi hai, isliye nahi bheja.")

    if not cloud_api_configured():
        # No automatic sending set up: the shopkeeper taps the link to send
        return _result(reminder, "approved", "Approved. Link par tap karke WhatsApp se bhejiye.", reminder["link"])

    outcome = send_template_message(
        reminder["phone"], reminder["customer_name"], format_rupees(reminder["amount"]), SHOP_NAME
    )
    if outcome.ok:
        db.update_reminder_status(reminder["reminder_id"], "sent")
        return _result(reminder, "sent", "WhatsApp se bhej diya.")
    db.update_reminder_status(reminder["reminder_id"], "failed")
    return _result(reminder, "failed", f"{outcome.detail}. Aap link se khud bhej sakte hain.", reminder["link"])


def send_whatsapp(state: GraphState) -> dict:
    """
    Step 11: sends only the approved reminders.
    - Outside 9 AM to 8 PM IST nothing is sent: they stay approved.
    - With the Cloud API set up we send the template; if that fails, or it
      is not set up, the shopkeeper gets wa.me links instead.
    """
    reminders = state.get("reminders") or []
    approved = set(state.get("approved") or [])
    note = state.get("reply") or ""
    if not reminders:
        return _reply(note or NO_REMINDERS_REPLY)

    can_send_now = is_sending_time()
    results = []
    for reminder in reminders:
        if reminder["reminder_id"] not in approved:
            results.append(_result(reminder, "rejected", "Reject kiya, bheja nahi."))
        elif not can_send_now:
            results.append(_result(reminder, "approved", "Approved hai, par abhi nahi bheja."))
        else:
            results.append(_send_one(reminder))

    lines = [f"- **{r['customer_name']}**: {r['detail']}" for r in results]
    text = "Reminders ka result:\n" + "\n".join(lines)
    if approved and not can_send_now:
        text += "\n\nReminder sirf subah 9 baje se shaam 8 baje ke beech bheje jaate hain."
    if note:
        text += f"\n\n{note}"
    return {"sent_results": results, **_reply(text)}


# ======================================================================
# unclear
# ======================================================================
def unclear(state: GraphState) -> dict:
    """The message could not be understood, so we show what the shopkeeper can say."""
    return _reply(
        "Mujhe samajh nahi aaya. Aap ye try kar sakte hain:\n"
        "- 'Sharma ji ko 2 kg dal udhaar'\n"
        "- 'Gupta ne 500 diye'\n"
        "- 'Sabse zyada kiska baaki hai?'\n"
        "- 'Reminders bhejo'"
    )
