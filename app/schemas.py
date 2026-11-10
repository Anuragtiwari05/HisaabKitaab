# schemas.py
# Job of this file: the "forms" (Pydantic models) that the AI must fill in.
# With structured output, the model returns data in exactly this shape
# instead of free text, so our code can trust it.

from typing import Literal

from pydantic import BaseModel, Field, field_validator

# Words people add to a name out of respect. They are not part of the name.
HONORIFICS = {
    "ji", "bhai", "bhaiya", "sahab", "sahib", "aunty", "auntie", "uncle",
    "didi", "madam", "mam", "sir", "shri", "shree", "mr", "mrs",
}

Intent = Literal["add_entry", "ask_question", "send_reminders", "update_phone", "unclear"]
EntryType = Literal["credit", "payment"]


def clean_customer_name(name: str | None) -> str:
    """
    Makes a customer name tidy: 'sharma ji' becomes 'Sharma'.
    Removes respect words (ji, bhai, ...) and fixes the capital letters.
    The database ignores capitals anyway, but this keeps names looking neat.
    """
    words = (name or "").split()
    words = [word for word in words if word.lower().strip(".") not in HONORIFICS]
    cleaned = " ".join(words).strip()
    # Only fix capitals when the name is all small or all big letters
    if cleaned.islower() or cleaned.isupper():
        cleaned = " ".join(word.capitalize() for word in cleaned.split())
    return cleaned


class Understanding(BaseModel):
    """What the shopkeeper wants, decided by the first AI step."""

    intent: Intent = Field(
        description=(
            "add_entry: the shopkeeper tells about udhaar given or a payment received. "
            "ask_question: asks about balances, dues, history or overdue customers. "
            "send_reminders: wants payment reminders sent to customers. "
            "update_phone: wants to save or change a customer's phone number. "
            "unclear: anything else, or too vague to act on."
        )
    )
    is_clarification_answer: bool = Field(
        description=(
            "True only if there are pending incomplete entries AND this message is the "
            "shopkeeper's answer to the clarification question we asked. "
            "False for new, unrelated messages."
        )
    )


class ItemLine(BaseModel):
    """One item in a credit entry, like '2 kg dal'."""

    name: str = Field(description="Item name as the owner said it, in Roman letters, e.g. dal, chawal, tel, cheeni")
    quantity: float | None = Field(default=None, description="How many units, e.g. 2. Null if not said.")
    unit: str | None = Field(default=None, description="Unit like kg, g, litre, ml, piece, dozen, packet. Null if not said.")


class ExtractedEntry(BaseModel):
    """One credit (udhaar) or payment that the AI read from the message."""

    customer_name: str = Field(description="Customer name only, without ji, bhai, aunty etc.")
    type: EntryType = Field(
        description="credit when the customer took goods on udhaar, payment when the customer paid money"
    )
    items: list[ItemLine] = Field(
        default_factory=list,
        description="ALL the goods this amount is for (several items can share one entry). Empty for payments.",
    )
    amount: int | None = Field(
        default=None,
        description=(
            "Whole rupees, ONLY if the owner clearly said it. If one total was said for several items, "
            "this is that ONE total for the whole entry (never split it). Never calculate or guess. Null otherwise."
        ),
    )
    phone: str | None = Field(default=None, description="Customer phone number if mentioned, else null")

    @field_validator("customer_name", mode="before")
    @classmethod
    def tidy_name(cls, value: str | None) -> str:
        """Removes honorifics like 'ji' from the name."""
        return clean_customer_name(value)

    @field_validator("amount", mode="before")
    @classmethod
    def whole_rupees(cls, value: float | None) -> int | None:
        """Rounds a float amount to whole rupees (the database stores integers)."""
        return None if value is None else round(float(value))


class Entry(ExtractedEntry):
    """An entry after our code has worked on it. Adds a flag the AI never sets."""

    amount_from_price_list: bool = False


class ExtractedEntries(BaseModel):
    """Everything found in one message. The list can hold several entries."""

    entries: list[ExtractedEntry] = Field(default_factory=list)


class PhoneUpdate(BaseModel):
    """A request to save a phone number for a customer."""

    customer_name: str = Field(description="Customer name only, without ji, bhai etc.")
    phone: str = Field(description="The phone number exactly as the shopkeeper wrote it")

    @field_validator("customer_name", mode="before")
    @classmethod
    def tidy_name(cls, value: str | None) -> str:
        """Removes honorifics like 'ji' from the name."""
        return clean_customer_name(value)
