# shop_api.py
# Job of this file: the web routes of the online shop.
#   public_shop_router: open to everyone (the customer shop)
#       GET  /api/shop/catalogue   categories and products for the shop page
#       POST /api/orders           place an order, get the WhatsApp link back
#   admin_shop_router: only with the shopkeeper's login cookie
#       products, categories and orders (the /admin/products and /admin/orders pages)
# The rules (pricing, messages, khata) live in orders.py. This file only
# turns web requests into those calls and errors into HTTP answers.

import logging
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints

from app import auth
from app import database as db
from app import orders
from app.config import SHOP_NAME
from app.prices import product_keywords

logger = logging.getLogger(__name__)

public_shop_router = APIRouter()
admin_shop_router = APIRouter(dependencies=[Depends(auth.require_admin)])

# At most 20 orders per hour from one IP address (on top of 5 per phone number),
# so one person cannot flood the shop with orders using many phone numbers
order_ip_limiter = auth.RateLimiter(limit=20, window_seconds=60 * 60)

# Text that is trimmed and must not be empty
Name80 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Unit30 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


# ======================================================================
# Request shapes
# ======================================================================
class CartLine(BaseModel):
    """One item in the customer's cart."""

    product_id: int
    quantity: int = Field(ge=1, le=orders.MAX_QUANTITY)
    # The price the customer saw. Only used to notice that the price changed.
    expected_price: int | None = Field(default=None, ge=1)


class OrderRequest(BaseModel):
    """The cart and the checkout form. Lengths are cut down again in orders.py."""

    items: list[CartLine] = Field(min_length=1, max_length=orders.MAX_CART_LINES)
    name: str = Field(max_length=200)
    phone: str = Field(max_length=30)
    address: str = Field(max_length=1000)
    landmark: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=1000)


class CategoryCreate(BaseModel):
    """A new category."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    emoji: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8)] = ""


class CategoryUpdate(BaseModel):
    """Rename a category and/or change its emoji."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    emoji: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8)] | None = None


class ProductCreate(BaseModel):
    """A new product. The price is in whole rupees."""

    category_id: int
    name: Name80
    price: int = Field(ge=1, le=1_000_000)
    unit: Unit30


class ProductUpdate(BaseModel):
    """Any of these can be changed. Fields that are left out stay as they are."""

    name: Name80 | None = None
    price: int | None = Field(default=None, ge=1, le=1_000_000)
    unit: Unit30 | None = None
    is_available: bool | None = None
    category_id: int | None = None


class MoveRequest(BaseModel):
    """Move an item one place up or down."""

    direction: Literal["up", "down"]


class StatusRequest(BaseModel):
    """The new status of an order."""

    status: Literal["new", "confirmed", "delivered", "cancelled"]


# ======================================================================
# Small helpers
# ======================================================================
def _error(status: int, detail: str, **extra: object) -> JSONResponse:
    """A JSON error. `detail` is a short code or sentence; extra fields are added next to it."""
    return JSONResponse(status_code=status, content={"detail": detail, **extra})


def _not_found(what: str) -> HTTPException:
    """The 404 error for a missing category, product or order."""
    return HTTPException(status_code=404, detail=f"{what} not found.")


# ======================================================================
# Public: the customer shop
# ======================================================================
@public_shop_router.get("/api/shop/catalogue")
def shop_catalogue() -> dict:
    """
    What the customer shop shows: the shop name and every category that has
    products, each product with its price, unit, stock and Hinglish search
    keywords. Out of stock products are included (they are shown greyed out).
    """
    categories = []
    for category in db.get_catalogue():
        if not category["products"]:
            continue  # an empty category is not shown to customers
        products = [
            {
                "id": product["id"],
                "name": product["name"],
                "unit": product["unit"],
                "price": product["price"],
                "is_available": product["is_available"],
                "keywords": product_keywords(product),
            }
            for product in category["products"]
        ]
        categories.append(
            {"id": category["id"], "name": category["name"], "emoji": category["emoji"], "products": products}
        )
    return {"shop": {"name": SHOP_NAME}, "categories": categories}


@public_shop_router.post("/api/orders")
def place_order(request: OrderRequest, http_request: Request) -> JSONResponse:
    """
    Places an order. The server prices every item from the database (the
    browser's prices are never trusted), saves the order and returns
    {order_id, total, items, whatsapp_url}. Other answers:
      422 a form field is wrong (with "field"), 409 the cart changed (with "changes"),
      429 too many orders.
    """
    if not order_ip_limiter.allow(auth.client_ip(http_request)):
        return _error(429, "too_many_orders")

    cart = [line.model_dump() for line in request.items]
    customer = {
        "name": request.name,
        "phone": request.phone,
        "address": request.address,
        "landmark": request.landmark,
        "note": request.note,
    }
    try:
        result = orders.place_order(cart, customer)
    except orders.OrderInvalid as error:
        return _error(422, error.message, field=error.field)
    except orders.CartChanged as error:
        return _error(409, "cart_changed", changes=error.changes)
    except orders.OrderRateLimited:
        return _error(429, "too_many_orders")
    except Exception:  # noqa: BLE001 - the customer gets a short message, the details go to the log
        logger.exception("Placing an order failed")
        return _error(500, "Something went wrong. Please try again in a moment.")

    return JSONResponse(
        content={
            "order_id": result["order_id"],
            "total": result["total"],
            "items": result["items"],
            "whatsapp_url": result["whatsapp_url"],
        }
    )


# ======================================================================
# Admin: products and categories
# ======================================================================
@admin_shop_router.get("/api/admin/catalogue")
def admin_catalogue() -> list[dict]:
    """
    Every category (even empty ones) with all its products, available or not.
    Each product also gets its Hinglish search keywords, for the search box.
    """
    return [
        {**category, "products": [{**p, "keywords": product_keywords(p)} for p in category["products"]]}
        for category in db.get_catalogue()
    ]


@admin_shop_router.post("/api/admin/categories")
def create_category(request: CategoryCreate) -> dict:
    """Adds a category at the end of the list."""
    try:
        return db.add_category(request.name, request.emoji)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="A category with this name already exists.")


@admin_shop_router.patch("/api/admin/categories/{category_id}")
def edit_category(category_id: int, request: CategoryUpdate) -> dict:
    """Renames a category and/or changes its emoji."""
    try:
        category = db.update_category(category_id, request.name, request.emoji)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="A category with this name already exists.")
    if category is None:
        raise _not_found("Category")
    return category


@admin_shop_router.post("/api/admin/categories/{category_id}/move")
def move_category(category_id: int, request: MoveRequest) -> dict:
    """Moves a category one place up or down."""
    if not db.move_category(category_id, request.direction):
        raise _not_found("Category")
    return {"ok": True}


@admin_shop_router.delete("/api/admin/categories/{category_id}")
def remove_category(category_id: int) -> dict:
    """Deletes a category, but only when it has no products (409 otherwise)."""
    outcome = db.delete_category(category_id)
    if outcome == "not_found":
        raise _not_found("Category")
    if outcome == "has_products":
        raise HTTPException(status_code=409, detail="Move or delete the products in this category first.")
    return {"ok": True}


@admin_shop_router.post("/api/admin/products")
def create_product(request: ProductCreate) -> dict:
    """Adds a product at the end of its category."""
    product = db.add_product(request.category_id, request.name, request.price, request.unit)
    if product is None:
        raise _not_found("Category")
    return product


@admin_shop_router.patch("/api/admin/products/{product_id}")
def edit_product(product_id: int, request: ProductUpdate) -> dict:
    """Changes the name, price, unit, stock or category of a product."""
    changes = request.model_dump(exclude_none=True)
    if "category_id" in changes and not any(c["id"] == changes["category_id"] for c in db.list_categories()):
        raise _not_found("Category")
    product = db.update_product(product_id, changes)
    if product is None:
        raise _not_found("Product")
    return product


@admin_shop_router.post("/api/admin/products/{product_id}/move")
def move_product(product_id: int, request: MoveRequest) -> dict:
    """Moves a product one place up or down inside its category."""
    if not db.move_product(product_id, request.direction):
        raise _not_found("Product")
    return {"ok": True}


@admin_shop_router.delete("/api/admin/products/{product_id}")
def remove_product(product_id: int) -> dict:
    """Deletes a product. Old orders keep their own copy of its name and price."""
    if not db.delete_product(product_id):
        raise _not_found("Product")
    return {"ok": True}


# ======================================================================
# Admin: orders
# ======================================================================
@admin_shop_router.get("/api/admin/orders-summary")
def orders_summary() -> dict:
    """How many orders are in each status. "new" drives the badge in the menu."""
    counts = db.count_orders_by_status()
    return {status: counts.get(status, 0) for status in orders.ORDER_STATUSES}


@admin_shop_router.get("/api/admin/orders")
def list_orders(status: str | None = None) -> list[dict]:
    """Orders newest first. Add ?status=new (or confirmed, delivered, cancelled) to filter."""
    if status is not None and status not in orders.ORDER_STATUSES:
        raise HTTPException(status_code=422, detail="Unknown status.")
    return db.list_orders(status)


@admin_shop_router.get("/api/admin/orders/{order_id}")
def order_detail(order_id: int) -> dict:
    """One order with its items."""
    order = db.get_order(order_id)
    if order is None:
        raise _not_found("Order")
    return order


@admin_shop_router.patch("/api/admin/orders/{order_id}/status")
def change_order_status(order_id: int, request: StatusRequest) -> dict:
    """Changes an order's status."""
    if not db.set_order_status(order_id, request.status):
        raise _not_found("Order")
    return {"id": order_id, "status": request.status}


@admin_shop_router.post("/api/admin/orders/{order_id}/khata")
def add_order_to_khata(order_id: int) -> dict:
    """Adds the order to the customer's khata as one udhaar entry (once only, 409 if repeated)."""
    try:
        return orders.add_order_to_khata(order_id)
    except orders.OrderNotFound:
        raise _not_found("Order")
    except orders.KhataRefused as error:
        message = (
            "A cancelled order cannot be added to the khata."
            if error.reason == "cancelled"
            else "This order is already in the khata."
        )
        raise HTTPException(status_code=409, detail=message)
