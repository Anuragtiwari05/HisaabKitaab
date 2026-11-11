# nodes.py
# Job of this file: every step (node) of the graph.
# A node is a function that reads the state and returns the fields to change.
# Steps that need language skills use Gemini; the rest are plain Python,
# especially anything that touches money.
# The shopkeeper's chosen language (state["language"]) decides which language
# the replies are written in. See i18n.py for the fixed sentences.

import logging
from datetime import date

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt

from app import database as db
from app.formatting import IST, days_since, format_rupees
from app.i18n import LANGUAGE_NAMES, clean_language, t
from app.llm import ask_structured, get_llm, message_text
from app.messages import reminder_message
from app.prices import compute_total, load_shop_products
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
    is_valid_stored_number,
    normalize_phone,
    send_template_message,
)

logger = logging.getLogger(__name__)

HISTORY_LIMIT = 12  # how many recent messages the answer agent sees


# ======================================================================
# Small helpers
# ======================================================================
def _lang(state: GraphState) -> str:
    """The language chosen for this conversation (English if none)."""
    return clean_language(state.get("language"))


def _shop_id(state: GraphState) -> int:
    """The shop this conversation belongs to. The API always puts it in the state; nothing runs without it."""
    return state["shop_id"]


def _shop(state: GraphState) -> dict:
    """The shop's settings (name, overdue_days...) from the database, with safe defaults if it is gone."""
    return db.get_shop(_shop_id(state)) or {"name": "the shop", "overdue_days": 30}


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
The owner may write in English, Hindi, Marathi or Hinglish (Hindi in English letters), often with spelling mistakes.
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
EXTRACT_SYSTEM = """You turn notes of a kirana shop owner into ledger entries.
The notes are typed or come from a voice note, in English, Hindi (Devanagari), Marathi (Devanagari)
or Hinglish. Voice notes ramble, repeat words and contain fillers (haan, matlab, accha, toh, suno, na,
dekho, bas). Ignore all fillers and repetition. A repeated number ("450, haan 450") is ONE amount.
Rules:
- type is "credit" when the customer took goods on udhaar (udhaar, likh do, le gaye, liya, liye, baaki).
  type is "payment" when the customer paid money (diye, de gaye, jama, mila, paid).
- customer_name is the name only, written in English (Roman) letters even if the note is in
  Devanagari. Drop ji, bhai, bhaiya, aunty, sahab.
- items: the goods bought, each with quantity and unit (kg, g, litre, ml, piece, dozen, packet).
  Write each item name as the owner said it in Roman letters (dal, chawal, tel, cheeni), fixing spelling.
- amount: whole rupees, ONLY when the owner clearly said an amount. Never calculate or guess an amount
  from item prices. If no amount is said for an entry, leave it null.
- phone: only if a phone number is written in the note.
How to build the entries:
1. ONE total for several items ("2 kilo dal aur 15 kilo chawal, total bill 1500"): make ONE credit entry
   with amount 1500 and ALL the items listed. Never split the total over the items.
2. Each item has its own amount ("dal ke 280, chawal ke 900"): make a separate entry for each item,
   each with its own amount and only its own item.
3. A mix (one total for some items, separate amounts for others): one entry for each stated amount,
   holding the items that amount belongs to.
4. No amount at all: ONE entry per customer holding all the items, with amount null.
5. Different customers get different entries. A payment is always its own entry.
Never invent entries."""


def needs_price_lookup(entry: Entry) -> bool:
    """True for a credit that lists items but has no amount yet."""
    return entry.amount is None and entry.type == "credit" and bool(entry.items)


def fill_amount_from_prices(entry: Entry, products: list[dict] | None = None) -> Entry:
    """
    If a credit has no amount, try to work it out from the prices: the shop's
    own products first (`products`, set on the Products page), and the built-in
    price list only for items that are not in the shop.
    If any item is unknown or has no quantity, the amount stays unknown.
    """
    if not needs_price_lookup(entry):
        return entry
    total = compute_total(((item.name, item.quantity, item.unit) for item in entry.items), products)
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
    entries = [Entry(**e.model_dump()) for e in extracted]
    # Read the shop's prices once (one database call), and only if some entry needs them
    products = load_shop_products(_shop_id(state)) if any(needs_price_lookup(entry) for entry in entries) else None
    entries = [fill_amount_from_prices(entry, products) for entry in entries]
    return {"entries": [entry.model_dump() for entry in entries]}


# ======================================================================
# 3. check_entries (plain Python, no AI)
# ======================================================================
def review_entries(entries: list[dict], language: str = "en") -> str | None:
    """
    Looks for missing or unclear details. Returns a question for the
    shopkeeper (in their language), or None when everything is clear.
    We never guess money.
    """
    if not entries:
        return t("no_entries", language)
    questions = []
    for entry in entries:
        name = entry.get("customer_name") or ""
        amount = entry.get("amount")
        items = format_items(entry.get("items") or [])
        if not name:
            questions.append(t("ask_customer", language, what=items or t("word_payment", language)))
        elif amount is None:
            if entry["type"] == "payment":
                questions.append(t("ask_amount_payment", language, name=name))
            else:
                questions.append(t("ask_amount_credit", language, name=name, items=items or t("word_goods", language)))
        elif amount <= 0:
            questions.append(t("amount_positive", language, name=name))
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
    question = review_entries(entries, _lang(state))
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
def _save_one_entry(shop_id: int, entry: dict, language: str) -> str:
    """Saves one entry in this shop's ledger and returns one reply line for it."""
    name = entry["customer_name"]
    phone = normalize_phone(entry.get("phone"))
    customer = db.find_customer(shop_id, name)
    is_new = customer is None
    if is_new:
        customer = db.add_customer(shop_id, name, phone)
    elif phone and not customer["phone"]:
        db.update_phone(shop_id, customer["id"], phone)

    db.add_transaction(shop_id, customer["id"], entry["type"], entry["amount"], format_items(entry.get("items") or []))
    balance = db.get_customer_summary(shop_id, name)["balance"]

    amount = format_rupees(entry["amount"])
    saved = t("credit_saved" if entry["type"] == "credit" else "payment_saved", language, amount=amount)
    line = f"- **{customer['name']}**{' ' + t('new_customer', language) if is_new else ''}: {saved}"
    if entry.get("amount_from_price_list"):
        line += " " + t("from_price_list", language)
    if balance > 0:
        line += " " + t("balance_due", language, balance=f"**{format_rupees(balance)}**")
    elif balance == 0:
        line += " " + t("balance_clear", language)
    else:
        line += " " + t("balance_advance", language, amount=format_rupees(-balance))
    if entry.get("phone") and not phone:
        line += " " + t("phone_not_saved", language)
    return line


def save_entries(state: GraphState) -> dict:
    """Step 5: saves every entry and replies with the updated balances."""
    language = _lang(state)
    lines = [_save_one_entry(_shop_id(state), entry, language) for entry in state["entries"]]
    return _reply(t("saved_header", language) + "\n" + "\n".join(lines))


# ======================================================================
# 6. answer_agent (the tools come from tools.py, run by the tools node)
# ======================================================================
AGENT_SYSTEM = """You are HisaabKitaab, the ledger assistant of the shop "{shop}".
Answer the owner's question in short, simple {language}.
Always use the tools to get balances, dues, history and overdue customers. Never invent
names or amounts. If a customer is not found, say so and mention similar names if the tool gave any.
Write money like Rs. 1,240 (keep the digits as they are). Use **bold** for names and amounts,
and short lists when there are many items. Keep customer names in English letters."""


def answer_agent(state: GraphState) -> dict:
    """
    Step 6: the model decides to call a tool or to answer.
    If it calls a tool, the graph runs it and comes back here.
    When it answers without a tool call, that text is the final reply.
    """
    language = _lang(state)
    window = trim_history(state["messages"])
    model = get_llm().bind_tools(TOOLS)
    system = AGENT_SYSTEM.format(shop=_shop(state)["name"], language=LANGUAGE_NAMES[language])
    response = model.invoke([SystemMessage(content=system)] + window)
    update: dict = {"messages": [response]}
    if not response.tool_calls:
        update["reply"] = message_text(response) or t("agent_no_answer", language)
    return update


# ======================================================================
# 7. update_phone
# ======================================================================
PHONE_SYSTEM = """The owner of a kirana shop wants to save a customer's phone number.
Return the customer name (without ji, bhai etc., in English letters) and the phone number exactly as written."""


def update_phone(state: GraphState) -> dict:
    """Step 7: validates and saves a customer's phone number."""
    language = _lang(state)
    result = ask_structured(PhoneUpdate, PHONE_SYSTEM, state["user_message"])
    if result is None:
        return _reply(t("phone_help", language))
    phone = normalize_phone(result.phone)
    if phone is None:
        return _reply(t("phone_invalid", language, phone=result.phone))
    customer = db.find_customer(_shop_id(state), clean_customer_name(result.customer_name))
    if customer is None:
        return _reply(t("phone_no_customer", language, name=result.customer_name))
    db.update_phone(_shop_id(state), customer["id"], phone)
    return _reply(t("phone_saved", language, name=customer["name"], phone=phone))


# ======================================================================
# 8. find_overdue (plain Python, no AI)
# ======================================================================
def find_overdue(state: GraphState) -> dict:
    """Step 8: finds customers who owe money and have not paid for the shop's overdue_days."""
    customers = db.get_overdue_customers(_shop_id(state), _shop(state)["overdue_days"])
    overdue = [
        {
            "id": c["id"],
            "name": c["name"],
            "phone": c["phone"],
            "balance": c["balance"],
            "days_overdue": days_since(c["last_payment"] or c["first_credit"]),
            # The day of the last payment (or None), as text so it can be saved with the graph state
            "last_payment": c["last_payment"].astimezone(IST).date().isoformat() if c["last_payment"] else None,
        }
        for c in customers
    ]
    if not overdue:
        return {"overdue": [], **_reply(t("no_reminders", _lang(state)))}
    return {"overdue": overdue}


# ======================================================================
# 9. draft_reminders
# ======================================================================
REMINDER_SYSTEM = """You write WhatsApp payment reminders for a small kirana shop in India.
Write the message in {language}, 1 to 2 short lines.
Be warm, polite and respectful. Greet the customer by name with "ji" (Roman letters for the name).
Say that a payment is pending and thank them.
Do NOT write the shop name or the amount: the shop name and the amount in bold are added below your text.
Never be rude, never threaten, no emojis, no asterisks. Output only the message text."""


def draft_reminders(state: GraphState) -> dict:
    """
    Step 9: writes one polite message per customer, saves it as a draft
    and builds a wa.me link. Customers without a valid phone are skipped.
    """
    language = _lang(state)
    shop_id = _shop_id(state)
    shop_name = _shop(state)["name"]
    # normalize_phone also accepts older numbers saved without the 91 prefix
    with_phone = [{**c, "phone": normalize_phone(c["phone"])} for c in state["overdue"] if normalize_phone(c["phone"])]
    skipped = [c["name"] for c in state["overdue"] if not normalize_phone(c["phone"])]

    system = REMINDER_SYSTEM.format(language=LANGUAGE_NAMES[language])
    prompts = [
        [
            SystemMessage(content=system),
            HumanMessage(
                content=(
                    f"Shop: {shop_name}\nCustomer: {c['name']}\nPending amount: {format_rupees(c['balance'])}\n"
                    f"Days since last payment: {c['days_overdue']}"
                )
            ),
        ]
        for c in with_phone
    ]
    replies = get_llm().batch(prompts) if prompts else []

    reminders = []
    for customer, response in zip(with_phone, replies):
        fallback = t("fallback_reminder", language, name=customer["name"])
        last_payment = customer.get("last_payment")
        # The polite sentence comes from the AI; the shop name and the bold balance are added by messages.py
        text = reminder_message(
            shop_name,
            message_text(response) or fallback,
            customer["balance"],
            date.fromisoformat(last_payment) if last_payment else None,
            language,
        )
        reminders.append(
            {
                "reminder_id": db.add_reminder(shop_id, customer["id"], text),
                "customer_id": customer["id"],
                "customer_name": customer["name"],
                "phone": customer["phone"],
                "amount": customer["balance"],
                "days_overdue": customer["days_overdue"],
                "message": text,
                "link": build_wa_link(customer["phone"], text),
            }
        )

    note = t("skipped_note", language, names=", ".join(skipped)) if skipped else ""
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
        db.update_reminder_status(_shop_id(state), reminder["reminder_id"], status)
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


def _send_one(shop_id: int, shop_name: str, reminder: dict, language: str) -> dict:
    """Handles one APPROVED reminder of this shop: sends it, or gives a wa.me link."""
    if not is_valid_stored_number(reminder["phone"]):
        db.update_reminder_status(shop_id, reminder["reminder_id"], "failed")
        return _result(reminder, "failed", t("res_invalid_phone", language))

    if not cloud_api_configured():
        # No automatic sending set up: the shopkeeper taps the link to send
        return _result(reminder, "approved", t("res_link", language), reminder["link"])

    outcome = send_template_message(
        reminder["phone"], reminder["customer_name"], format_rupees(reminder["amount"]), shop_name
    )
    if outcome.ok:
        db.update_reminder_status(shop_id, reminder["reminder_id"], "sent")
        return _result(reminder, "sent", t("res_sent", language))
    db.update_reminder_status(shop_id, reminder["reminder_id"], "failed")
    return _result(reminder, "failed", t("res_failed_link", language, reason=outcome.detail), reminder["link"])


def send_whatsapp(state: GraphState) -> dict:
    """
    Step 11: sends only the approved reminders, right away.
    With the Cloud API set up we send the template; if that fails, or it
    is not set up, the shopkeeper gets wa.me links instead.
    """
    language = _lang(state)
    reminders = state.get("reminders") or []
    approved = set(state.get("approved") or [])
    note = state.get("reply") or ""
    if not reminders:
        return _reply(note or t("no_reminders", language))

    results = []
    shop_id = _shop_id(state)
    shop_name = _shop(state)["name"]
    for reminder in reminders:
        if reminder["reminder_id"] in approved:
            results.append(_send_one(shop_id, shop_name, reminder, language))
        else:
            results.append(_result(reminder, "rejected", t("res_rejected", language)))

    lines = [f"- **{r['customer_name']}**: {r['detail']}" for r in results]
    text = t("results_header", language) + "\n" + "\n".join(lines)
    if note:
        text += f"\n\n{note}"
    return {"sent_results": results, **_reply(text)}


# ======================================================================
# unclear
# ======================================================================
def unclear(state: GraphState) -> dict:
    """The message could not be understood, so we show what the shopkeeper can say."""
    return _reply(t("unclear", _lang(state)))
