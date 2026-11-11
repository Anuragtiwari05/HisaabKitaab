# image_ai.py
# Job of this file: draw category and product pictures with the Gemini image model.
#   1. One fixed STYLE sentence, so every picture looks like it belongs to the same shop.
#   2. A clear English SUBJECT for every category and product (never a branded packet).
#   3. generate_image(): sends the prompt to Gemini and returns the picture bytes.
#   4. looks_clean(): asks a Gemini text model to look at a picture and say if it
#      contains text, letters or logos (the script then draws it again).
# The Gemini API documentation used (https://aistudio.google.com/docs/image-generation):
#   - Endpoint  POST https://generativelanguage.googleapis.com/v1beta/interactions
#   - Header    x-goog-api-key: <GEMINI_API_KEY>
#   - Body      {"model": IMAGE_MODEL, "input": "<prompt>",
#                "response_format": {"type": "image", "aspect_ratio": "1:1"}}
#   - Models    gemini-nano-banana-2.1 (recommended), gemini-3.1-flash-lite-image (fastest),
#               gemini-3.1-flash-image, gemini-3-pro-image.
#   - Price     about 3.4 US cents (USD 0.0336) per 1K picture. Image models are NOT on the free
#               plan: with a free key Google answers 429 "limit: 0 requests per day on Free Tier".
# The picture comes back as base64 text. Because the exact answer layout is not given as a raw
# example in the docs, the reader (find_image_bytes) accepts every layout the docs mention.
# No database and no web code here.

import base64
import logging

import requests

from app.config import GEMINI_API_KEY, IMAGE_MODEL

logger = logging.getLogger(__name__)

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
TIMEOUT_SECONDS = 120

# The one style used for EVERY picture
STYLE = (
    "A clean, bright, flat 3D style illustration of {subject}, centered, soft natural lighting, "
    "plain very light cream background, no text, no letters, no brand names, no logos, "
    "no packaging labels, square, high quality, appetizing, suitable for a grocery app icon."
)

# What to draw for each category (the key is the category name in the shop)
CATEGORY_SUBJECTS = {
    "Dal": "a small heap of yellow toor dal lentils and a bowl of dal",
    "Rice": "a bowl of white basmati rice grains",
    "Chips and namkeen": "a bowl of crispy potato chips and spicy namkeen",
    "Atta and flour": "a bowl of wheat flour with wheat stalks",
    "Oil and ghee": "a glass jar of golden cooking oil and a bowl of ghee",
    "Sugar and salt": "two small bowls, one with white sugar and one with salt",
    "Spices": "small bowls of colourful Indian spices, turmeric, red chilli, cumin",
    "Tea and noodles": "a cup of Indian chai and a bowl of instant noodles",
    "Biscuits": "a plate of round golden biscuits",
    "Dairy": "a glass of milk, a bowl of curd and a block of paneer",
    "Cold drinks": "a glass of cold fizzy drink with ice cubes",
    "Vegetables": "fresh potatoes, onions and tomatoes",
    "Soaps and cleaning": "a bar of soap, a bottle of liquid detergent and a sponge",
}

# What to draw for each starter product. Packaged items show the food or item, never a branded packet.
PRODUCT_SUBJECTS = {
    "Toor dal": "toor dal lentils, a small heap of yellow split pigeon peas in a bowl",
    "Moong dal": "moong dal, a bowl of small yellow split green gram lentils",
    "Chana dal": "chana dal, a bowl of golden yellow split chickpeas",
    "Masoor dal": "masoor dal, a bowl of orange red lentils",
    "Basmati rice": "basmati rice, a bowl of long white rice grains",
    "Sona Masoori rice": "a bowl of medium grain white raw rice",
    "Kolam rice": "a bowl of small short grain white raw rice",
    "Classic salted chips": "a bowl of plain golden salted potato chips",
    "Masala chips": "masala potato chips in a bowl, golden chips sprinkled with red spice",
    "Cream and onion chips": "a bowl of potato chips with a few spring onion pieces",
    "Tomato chips": "a bowl of orange potato chips with a fresh tomato beside it",
    "Peri peri chips": "a bowl of spicy red potato chips with small red chillies",
    "Chilli lemon chips": "a bowl of potato chips with a lemon slice and a green chilli",
    "Cheese chips": "a bowl of golden cheese flavoured chips with a small piece of cheese",
    "Corn puffs": "a bowl of golden crunchy corn puffs",
    "Aloo bhujia": "a bowl of thin crispy yellow potato bhujia namkeen",
    "Wheat atta": "a bowl of fine wheat flour with a few wheat stalks",
    "Besan": "a bowl of pale yellow gram flour besan",
    "Maida": "a bowl of fine white refined flour",
    "Suji": "a bowl of coarse cream coloured semolina rava",
    "Sunflower oil": "a clear glass bottle of golden sunflower oil with a sunflower flower",
    "Mustard oil": "a glass bottle of amber mustard oil with a few yellow mustard flowers",
    "Ghee": "a glass jar of golden ghee, clarified butter",
    "Sugar": "a bowl of white sugar crystals with a spoon",
    "Salt": "a bowl of white salt crystals with a spoon",
    "Jaggery": "golden brown jaggery gud blocks",
    "Turmeric powder": "a bowl of bright yellow turmeric powder with a turmeric root",
    "Red chilli powder": "a bowl of red chilli powder with a few dried red chillies",
    "Coriander powder": "a bowl of green brown coriander powder with fresh coriander leaves",
    "Jeera": "a bowl of cumin seeds",
    "Garam masala": "a bowl of dark garam masala spice powder with whole spices around it",
    "Mustard seeds": "a bowl of small round black mustard seeds",
    "Tea leaves": "a heap of dry dark tea leaves in a small bowl",
    "Instant noodles": "a bowl of steaming instant noodles with chopsticks",
    "Glucose biscuits": "a plate of round plain golden glucose biscuits",
    "Marie biscuits": "a plate of light golden marie tea biscuits",
    "Cream biscuits": "a plate of round cream sandwich biscuits",
    "Salted crackers": "a plate of square salted crackers",
    "Butter cookies": "a plate of golden butter cookies",
    "Milk": "a glass of fresh white milk and a small jug",
    "Curd": "a bowl of fresh white curd with a spoon",
    "Paneer": "white paneer cubes on a small plate",
    "Butter": "a block of yellow butter on a small dish",
    "Eggs": "six brown eggs in a small basket",
    "Bread": "a loaf of sliced white bread",
    "Cola drink": "a tall glass of dark fizzy cola drink with ice cubes",
    "Orange drink": "a tall glass of orange juice drink with ice and an orange slice",
    "Lemon soda": "a tall glass of sparkling lemon soda with ice and a lemon slice",
    "Packaged water": "a glass of clear drinking water and a plain water bottle without any label",
    "Potato": "three fresh potatoes",
    "Onion": "three fresh red onions",
    "Tomato": "three fresh red tomatoes with a green stem",
    "Bathing soap": "a bar of soap with a few soap bubbles",
    "Detergent powder": "a heap of white washing powder in a scoop with soap bubbles",
    "Dish wash bar": "a green dish wash bar with a sponge",
    "Toothpaste": "a toothbrush with a swirl of white toothpaste",
    "Floor cleaner": "a plain bottle of floor cleaner liquid with a mop and bubbles",
    "Hand wash": "a plain soap dispenser bottle with foam bubbles",
}


class AiImageError(Exception):
    """
    The picture could not be drawn. `code` says why:
      no_quota      the key is on the free plan (or out of credit): image models need a paid plan
      rate_limited  too many requests right now, try again after `retry_after` seconds
      bad_key       the key was not accepted
      bad_request   the model name or the request was not accepted
      no_image      Google answered but there was no picture in it (for example it was blocked)
      unavailable   Google could not be reached or had a server problem
    """

    def __init__(self, code: str, retry_after: int | None = None, detail: str = "") -> None:
        """Remembers the reason, how long to wait (rate limits) and a short detail for the log."""
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after
        self.detail = detail


def subject_for(kind: str, name: str, unit: str | None = None) -> str:
    """
    What to draw for a category or product. Known names have a written subject.
    A name we have not written a subject for (a product the shopkeeper added) gets a
    generic one that asks for the item itself, never a branded packet.
    """
    table = CATEGORY_SUBJECTS if kind == "category" else PRODUCT_SUBJECTS
    if name in table:
        return table[name]
    if kind == "category":
        return f"a few typical items of the grocery category {name}"
    return f"{name}, shown as the food or item itself and not as a branded packet"


def build_prompt(subject: str) -> str:
    """The full prompt: the one shared style around the subject."""
    return STYLE.format(subject=subject)


def find_image_bytes(answer: object) -> bytes | None:
    """
    Looks through the JSON answer of Gemini for the picture and returns its bytes.
    It accepts the layouts the docs mention: an item with "type": "image" and base64
    "data" (Interactions API, also nested in steps/outputs/content lists), or "inlineData" /
    "inline_data" with "data" (generateContent style). Returns None if there is no picture.
    """
    if isinstance(answer, dict):
        data = answer.get("data")
        if answer.get("type") == "image" and isinstance(data, str) and data:
            return _decode(data)
        for key in ("inlineData", "inline_data"):
            inline = answer.get(key)
            if isinstance(inline, dict) and isinstance(inline.get("data"), str):
                return _decode(inline["data"])
        for value in answer.values():
            found = find_image_bytes(value)
            if found:
                return found
    elif isinstance(answer, list):
        for value in answer:
            found = find_image_bytes(value)
            if found:
                return found
    return None


def _decode(text: str) -> bytes | None:
    """Turns base64 text into bytes (None if it is not valid base64)."""
    try:
        return base64.b64decode(text, validate=False)
    except ValueError:
        return None


def generate_image(prompt: str, model: str | None = None) -> bytes:
    """
    Asks Gemini to draw the prompt and returns the picture bytes (PNG or JPEG, the
    pipeline in images.py turns it into a 600 x 600 WebP). Raises AiImageError.
    """
    body = {
        "model": model or IMAGE_MODEL,
        "input": prompt,
        "response_format": {"type": "image", "aspect_ratio": "1:1"},
    }
    headers = {"x-goog-api-key": GEMINI_API_KEY or "", "Content-Type": "application/json"}
    try:
        response = requests.post(API_URL, headers=headers, json=body, timeout=TIMEOUT_SECONDS)
    except requests.RequestException as error:
        logger.warning("Gemini image request failed: %s", type(error).__name__)
        raise AiImageError("unavailable", detail=type(error).__name__)

    if response.status_code == 429:
        text = response.text.lower()
        # "limit: 0 requests per day on Free Tier" or "check your plan and billing": not a short wait
        if "free tier" in text or "billing" in text or "limit: 0" in text:
            raise AiImageError("no_quota", detail="Image models need a paid Gemini plan")
        retry = response.headers.get("retry-after", "")
        raise AiImageError("rate_limited", retry_after=int(retry) if retry.isdigit() else None)
    if response.status_code in (401, 403):
        raise AiImageError("bad_key")
    if response.status_code in (400, 404):
        raise AiImageError("bad_request", detail=response.text[:200])
    if not response.ok:
        raise AiImageError("unavailable", detail=str(response.status_code))
    try:
        data = find_image_bytes(response.json())
    except ValueError:
        data = None
    if not data:
        raise AiImageError("no_image")
    return data


# ======================================================================
# Checking a picture for text and logos
# ======================================================================
CHECK_QUESTION = (
    "Look at this picture. Does it contain ANY visible text, letters, numbers, brand names, logos "
    "or packaging labels? Answer with exactly one word: YES or NO."
)


def looks_clean(picture: bytes, mime_type: str = "image/png") -> bool:
    """
    Asks a Gemini text model (normal, not an image model) to look at the picture and say
    whether it shows text or logos. True means clean. If the check itself fails for any
    reason, the picture is accepted (the check is a help, not a gate).
    """
    from langchain_core.messages import HumanMessage

    from app.llm import get_llm, message_text

    encoded = base64.b64encode(picture).decode("ascii")
    message = HumanMessage(
        content=[
            {"type": "text", "text": CHECK_QUESTION},
            {"type": "image_url", "image_url": f"data:{mime_type};base64,{encoded}"},
        ]
    )
    try:
        answer = message_text(get_llm().invoke([message])).strip().upper()
    except Exception:  # noqa: BLE001 - never block a picture because the check failed
        logger.warning("Picture check failed", exc_info=True)
        return True
    return not answer.startswith("YES")
