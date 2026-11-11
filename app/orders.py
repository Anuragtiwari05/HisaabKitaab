# orders.py
# Job of this file: the rules of the online shop's orders. No web code here.
#   1. Check what the customer typed (name, phone, address...).
#   2. Price the cart from the CURRENT database prices. The browser's prices
#      are never trusted; they are only used to notice that a price changed.
#   3. Save the order, then build the WhatsApp message and the wa.me link.
#   4. "Add to khata as udhaar": one credit entry for the whole order, once only.
# The database is reached only through app.database, so tests can replace it.
# Every function works for ONE shop: the shop dict (id, name, whatsapp_number) or its shop_id
# comes from the web route, and products, orders and customers of other shops are never seen.


from app import database as db
from app.messages import order_message
from app.whatsapp import build_wa_link, normalize_phone

# One item can be ordered at most 50 times, and one cart holds at most 50 different items
MAX_QUANTITY = 50
MAX_CART_LINES = 50

# One phone number may place this many orders per hour
MAX_ORDERS_PER_PHONE_PER_HOUR = 5

ORDER_STATUSES = ("new", "confirmed", "delivered", "cancelled")


# ======================================================================
# Errors (the API turns each one into an HTTP status)
# ======================================================================
class OrderInvalid(ValueError):
    """Something the customer typed is not acceptable. `field` says which box."""

    def __init__(self, field_name: str, message: str) -> None:
        """Remembers the form field and a short English message."""
        super().__init__(message)
        self.field = field_name
        self.message = message


class CartChanged(Exception):
    """
    The cart no longer matches the shop: an item is gone, out of stock, or its
    price changed. `changes` lists them so the website can show a clear message.
    Each change is a dict: product_id, name, reason ("removed", "unavailable"
    or "price_changed"), old_price and new_price.
    """

    def __init__(self, changes: list[dict]) -> None:
        """Remembers what changed."""
        super().__init__("cart changed")
        self.changes = changes


class OrderRateLimited(Exception):
    """This phone number has placed too many orders in the last hour."""


class OrderNotFound(Exception):
    """There is no order with this id."""


class KhataRefused(Exception):
    """The order cannot be added to the khata. `reason` is "already_added" or "cancelled"."""

    def __init__(self, reason: str) -> None:
        """Remembers why it was refused."""
        super().__init__(reason)
        self.reason = reason


# ======================================================================
# Checking the customer's details
# ======================================================================
def clean_text(value: str | None, max_length: int) -> str:
    """Joins all whitespace (including new lines) into single spaces and trims the ends."""
    text = " ".join((value or "").split())
    return text[:max_length]


def validate_customer(name: str, phone: str, address: str, landmark: str | None, note: str | None) -> dict:
    """
    Cleans and checks the details from the checkout form.
    Returns {"name", "phone" (stored as 91XXXXXXXXXX), "address", "landmark", "note"}
    or raises OrderInvalid for the first wrong box.
    """
    clean_name = clean_text(name, 80)
    if len(clean_name) < 2:
        raise OrderInvalid("name", "Please enter your name.")

    stored_phone = normalize_phone(phone)
    if stored_phone is None:
        raise OrderInvalid("phone", "Enter a 10 digit mobile number starting with 6, 7, 8 or 9.")

    clean_address = clean_text(address, 300)
    if len(clean_address) < 5:
        raise OrderInvalid("address", "Please enter your full address.")

    return {
        "name": clean_name,
        "phone": stored_phone,
        "address": clean_address,
        "landmark": clean_text(landmark, 120),
        "note": clean_text(note, 300),
    }


# ======================================================================
# Pricing the cart
# ======================================================================
def merge_cart(cart: list[dict]) -> dict[int, dict]:
    """
    Checks the SHAPE of a cart (no database needed) and merges repeated products.
    A cart line is {"product_id", "quantity", "expected_price" (optional)}.
    Returns {product_id: {"quantity", "expected_price"}}.
    Raises OrderInvalid if the cart is empty or too big, or a quantity is not 1 to 50.
    """
    if not cart:
        raise OrderInvalid("items", "Your cart is empty.")

    wanted: dict[int, dict] = {}
    for line in cart:
        quantity = int(line["quantity"])
        if quantity < 1 or quantity > MAX_QUANTITY:
            raise OrderInvalid("items", f"You can order 1 to {MAX_QUANTITY} of each item.")
        product_id = int(line["product_id"])
        # If the same product appears twice, add the quantities together
        if product_id in wanted:
            wanted[product_id]["quantity"] += quantity
        else:
            wanted[product_id] = {"quantity": quantity, "expected_price": line.get("expected_price")}
    if len(wanted) > MAX_CART_LINES:
        raise OrderInvalid("items", f"A cart can hold at most {MAX_CART_LINES} different items.")
    if any(entry["quantity"] > MAX_QUANTITY for entry in wanted.values()):
        raise OrderInvalid("items", f"You can order 1 to {MAX_QUANTITY} of each item.")
    return wanted


def price_cart(cart: list[dict], products: dict[int, dict]) -> tuple[list[dict], int]:
    """
    Turns a cart into priced order lines using the database `products`
    ({id: product}). A cart line is {"product_id", "quantity", "expected_price"
    (optional: the price the customer saw)}.
    Returns (lines, total). Raises:
      OrderInvalid  if the cart is empty, too big, or a quantity is not 1 to 50;
      CartChanged   if a product is missing or out of stock, or its price differs
                    from expected_price.
    The price and name on every line always come from the database.
    """
    wanted = merge_cart(cart)

    lines: list[dict] = []
    changes: list[dict] = []
    for product_id, entry in wanted.items():
        product = products.get(product_id)
        if product is None:
            changes.append({"product_id": product_id, "name": "", "reason": "removed", "old_price": entry["expected_price"], "new_price": None})
            continue
        if not product["is_available"]:
            changes.append({"product_id": product_id, "name": product["name"], "reason": "unavailable", "old_price": entry["expected_price"], "new_price": product["price"]})
            continue
        # A product that counts its stock cannot be ordered beyond what is left
        stock = product.get("stock_quantity")
        if stock is not None and entry["quantity"] > stock:
            changes.append({"product_id": product_id, "name": product["name"], "reason": "unavailable", "old_price": entry["expected_price"], "new_price": product["price"]})
            continue
        expected = entry["expected_price"]
        if expected is not None and int(expected) != product["price"]:
            changes.append({"product_id": product_id, "name": product["name"], "reason": "price_changed", "old_price": int(expected), "new_price": product["price"]})
            continue
        lines.append(
            {
                "product_id": product_id,
                "product_name": product["name"],
                "unit": product["unit"],
                "price": product["price"],
                "quantity": entry["quantity"],
                "line_total": product["price"] * entry["quantity"],
            }
        )

    if changes:
        raise CartChanged(changes)
    return lines, sum(line["line_total"] for line in lines)


# ======================================================================
# The WhatsApp message
# ======================================================================
def build_order_message(
    shop_name: str,
    order_id: int,
    name: str,
    phone: str,
    lines: list[dict],
    total: int,
    address: str,
    landmark: str | None,
    note: str | None,
) -> str:
    """
    The text the customer sends to the shop on WhatsApp (bold shop name and order
    number, numbered items, bold total, then the customer's details).
    The layout itself lives in messages.order_message, like every other message.
    """
    return order_message(shop_name, order_id, name, phone, lines, total, address, landmark, note)


def build_order_link(whatsapp_number: str, message: str) -> str:
    """The wa.me link that opens WhatsApp to the shop's number with the message filled in."""
    return build_wa_link(whatsapp_number or "", message)


# ======================================================================
# Placing an order
# ======================================================================
def place_order(shop: dict, cart: list[dict], customer: dict) -> dict:
    """
    The whole checkout on the server, for ONE shop (`shop` holds its id, name and whatsapp_number):
      1. check the customer's details (raises OrderInvalid),
      2. refuse if this phone already placed 5 orders this hour (OrderRateLimited),
      3. price the cart from the database (OrderInvalid or CartChanged),
      4. save the order and its lines,
      5. build the WhatsApp message and link.
    `customer` holds name, phone, address, landmark and note as typed.
    Returns {"order_id", "total", "items", "message", "whatsapp_url"}.
    """
    details = validate_customer(
        customer.get("name", ""), customer.get("phone", ""), customer.get("address", ""),
        customer.get("landmark"), customer.get("note"),
    )

    # Check the cart's shape before spending any database call on it
    merge_cart(cart)

    if db.count_recent_orders_by_phone(shop["id"], details["phone"], hours=1) >= MAX_ORDERS_PER_PHONE_PER_HOUR:
        raise OrderRateLimited()

    # Only this shop's products are found: an id from another shop counts as removed
    products = db.get_products_by_ids(shop["id"], [line["product_id"] for line in cart])
    lines, total = price_cart(cart, products)

    order = db.create_order(
        shop["id"], details["name"], details["phone"], details["address"], details["landmark"], details["note"], total, lines
    )
    message = build_order_message(
        shop["name"], order["id"], details["name"], details["phone"], lines, total,
        details["address"], details["landmark"], details["note"],
    )
    return {
        "order_id": order["id"],
        "total": total,
        "items": lines,
        "message": message,
        "whatsapp_url": build_order_link(shop["whatsapp_number"], message),
    }


# ======================================================================
# Add to khata as udhaar
# ======================================================================
def add_order_to_khata(shop_id: int, order_id: int) -> dict:
    """
    Records the order as ONE credit (udhaar) entry for the order total, with all
    items listed. The customer is matched by name; if they are new, they are
    created with the order's phone (and address). It can happen only once per
    order, and not for a cancelled order.
    Returns {"customer_id", "customer_name", "transaction_id", "amount", "new_customer"}.
    Raises OrderNotFound or KhataRefused.
    """
    order = db.get_order(shop_id, order_id)
    if order is None:
        raise OrderNotFound()
    if order["status"] == "cancelled":
        raise KhataRefused("cancelled")
    if order["khata_added_at"] is not None:
        raise KhataRefused("already_added")
    # The database makes sure only one request can get past this point
    if not db.claim_order_for_khata(shop_id, order_id):
        raise KhataRefused("already_added")

    transaction_id = None
    try:
        customer = db.find_customer(shop_id, order["customer_name"])
        new_customer = customer is None
        if customer is None:
            customer = db.add_customer(shop_id, order["customer_name"], order["customer_phone"])
            db.update_address(shop_id, customer["id"], order["address"])
        else:
            # Fill in what is missing, never overwrite what the shopkeeper saved
            if not customer["phone"]:
                db.update_phone(shop_id, customer["id"], order["customer_phone"])
            saved = db.get_customer_by_id(shop_id, customer["id"])
            if saved and not saved["address"]:
                db.update_address(shop_id, customer["id"], order["address"])

        items_text = ", ".join(
            f"{item['product_name']} ({item['unit']}) x {item['quantity']}" for item in order["items"]
        )
        transaction_id = db.add_transaction(
            shop_id, customer["id"], "credit", order["total"], f"{items_text} (Order #{order_id})"
        )
        db.finish_khata_claim(shop_id, order_id, transaction_id)
    except Exception:
        # Let the shopkeeper try again, unless the credit was already saved
        # (then releasing would allow a second, duplicate credit)
        if transaction_id is None:
            db.release_khata_claim(shop_id, order_id)
        raise

    return {
        "customer_id": customer["id"],
        "customer_name": customer["name"],
        "transaction_id": transaction_id,
        "amount": order["total"],
        "new_customer": new_customer,
    }
