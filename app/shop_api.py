# shop_api.py
# Job of this file: the web routes of the online shops (every shop has its own Shop ID, the slug).
#   public_shop_router: open to everyone (the customer shop)
#       GET  /api/shops/{slug}            the shop's public details (404 when there is no such shop)
#       GET  /api/shops/{slug}/catalogue  categories and products for the shop page
#       POST /api/shops/{slug}/orders     place an order, get the WhatsApp link back
#       GET  /api/images/{id}             a product or category photo (cached for 30 days)
#   admin_shop_router: only with the shop owner's login cookie
#       products, categories and orders (the /admin/products and /admin/orders pages).
#       These routes never take a shop from the request: the shop_id comes from the login cookie.
# The rules (pricing, messages, khata) live in orders.py. This file only
# turns web requests into those calls and errors into HTTP answers.

import logging
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, StringConstraints

from app import auth
from app import database as db
from app import image_ai, orders, pexels
from app.delivery import delivery_status
from app import shops
from app.images import MAX_UPLOAD_BYTES, ImageRejected, process_image, validate_upload
from app.prices import product_keywords
from app.static_images import static_image_url

logger = logging.getLogger(__name__)

public_shop_router = APIRouter()
admin_shop_router = APIRouter()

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


# A name in another language: may be empty (empty means: show the English name)
OtherName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class CategoryUpdate(BaseModel):
    """Rename a category, change its emoji, or set its Hindi and Marathi names."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    emoji: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8)] | None = None
    name_hi: OtherName | None = None
    name_mr: OtherName | None = None


class ProductCreate(BaseModel):
    """A new product. The price is in whole rupees."""

    category_id: int
    name: Name80
    price: int = Field(ge=1, le=1_000_000)
    unit: Unit30
    # How many are in stock. Empty means: the shopkeeper does not count this product.
    stock_quantity: int | None = Field(default=None, ge=0, le=1_000_000)


class ProductUpdate(BaseModel):
    """Any of these can be changed. Fields that are left out stay as they are."""

    name: Name80 | None = None
    name_hi: OtherName | None = None
    name_mr: OtherName | None = None
    price: int | None = Field(default=None, ge=1, le=1_000_000)
    unit: Unit30 | None = None
    is_available: bool | None = None
    category_id: int | None = None
    # null clears the count (the product is not counted any more); a number sets it
    stock_quantity: int | None = Field(default=None, ge=0, le=1_000_000)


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


# The two fields that may be cleared (an empty text then means "no translation")
TRANSLATION_FIELDS = ("name_hi", "name_mr")
# A field that really can be null: no stock count
NULLABLE_FIELDS = ("stock_quantity",)


def _clean_changes(values: dict) -> dict:
    """
    Prepares the fields of an edit request. Only fields the browser really sent are kept.
    A null means "leave it as it is", except for the Hindi and Marathi names, where an
    empty text clears the translation (it is then stored as NULL and the shop shows English).
    """
    return {
        key: ((value or None) if key in TRANSLATION_FIELDS else value)
        for key, value in values.items()
        if value is not None or key in TRANSLATION_FIELDS or key in NULLABLE_FIELDS
    }


def _shop_by_slug(slug: str) -> dict:
    """The shop with this Shop ID, or a 404 whose detail is "shop_not_found" (the website shows its own page for it)."""
    shop = None if shops.slug_problem(shops.clean_slug(slug)) else db.get_shop_by_slug(shops.clean_slug(slug))
    if shop is None:
        raise HTTPException(status_code=404, detail="shop_not_found")
    return shop


def _not_found(what: str) -> HTTPException:
    """The 404 error for a missing category, product or order."""
    return HTTPException(status_code=404, detail=f"{what} not found.")


# ======================================================================
# Public: the customer shop
# ======================================================================
@public_shop_router.get("/api/shops/{slug}")
def shop_details(slug: str) -> dict:
    """The public details of a shop: what the website needs to greet a customer."""
    shop = _shop_by_slug(slug)
    return {
        "slug": shop["slug"], "name": shop["name"], "address": shop["address"], "phone": shop["phone"],
        "free_delivery_above": shop["free_delivery_above"],
    }


@public_shop_router.get("/api/shops/{slug}/catalogue")
def shop_catalogue(slug: str) -> dict:
    """
    What the customer shop shows: the shop name and every category that has
    products, each product with its price, unit, stock and Hinglish search
    keywords. Out of stock products are included (they are shown greyed out).
    """
    shop = _shop_by_slug(slug)
    full_catalogue = db.get_catalogue(shop["id"])
    categories = []
    for category in full_catalogue:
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
                "image_id": product.get("image_id"),
                # A picture file in the website's images folder (used when there is no database picture)
                "static_image_url": static_image_url("product", product["name"]),
                # Names in other languages (null means: show the English name)
                "name_hi": product.get("name_hi"),
                "name_mr": product.get("name_mr"),
            }
            for product in category["products"]
        ]
        # The category emoji stays in the database but is no longer sent: the shop shows photos
        categories.append(
            {
                "id": category["id"],
                "name": category["name"],
                "name_hi": category.get("name_hi"),
                "name_mr": category.get("name_mr"),
                "image_id": category.get("image_id"),
                "static_image_url": static_image_url("category", category["name"]),
                "products": products,
            }
        )
    # Pexels asks every app that shows its photos to link to Pexels, so the shop footer needs to know
    pexels_credit = any(
        item.get("image_source") == "pexels"
        for category in full_catalogue
        for item in [category, *category["products"]]
    )
    return {
        "shop": {"slug": shop["slug"], "name": shop["name"]},
        "categories": categories,
        "pexels_credit": pexels_credit,
        # The one free delivery amount (0 means no offer). The banner, cart and checkout read it from here.
        "free_delivery_above": shop["free_delivery_above"],
    }


# Photos never change (a new photo gets a new id), so browsers may keep them for 30 days
IMAGE_CACHE_CONTROL = "public, max-age=2592000, immutable"


@public_shop_router.get("/api/images/{image_id}")
def serve_image(image_id: int, request: Request) -> Response:
    """
    Sends one product or category photo (WebP). Long cache headers and an ETag let
    the browser reuse it without asking again; if it asks, the answer is a tiny 304.
    """
    etag = f'"img-{image_id}"'
    headers = {"ETag": etag, "Cache-Control": IMAGE_CACHE_CONTROL}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    image = db.get_image(image_id)
    if image is None:
        raise _not_found("Image")
    return Response(content=bytes(image["data"]), media_type=image["content_type"], headers=headers)


@public_shop_router.post("/api/shops/{slug}/orders")
def place_order(slug: str, request: OrderRequest, http_request: Request) -> JSONResponse:
    """
    Places an order in the shop with this Shop ID. The server prices every item from that
    shop's database rows (the browser's prices are never trusted; a product of another shop
    counts as removed), saves the order and returns
    {order_id, total, items, whatsapp_url}. Other answers:
      422 a form field is wrong (with "field"), 409 the cart changed (with "changes"),
      429 too many orders.
    """
    shop = _shop_by_slug(slug)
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
        result = orders.place_order(shop, cart, customer)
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
            "delivery": delivery_status(result["total"], shop["free_delivery_above"]),
        }
    )


# ======================================================================
# Admin: products and categories
# ======================================================================
@admin_shop_router.get("/api/admin/catalogue")
def admin_catalogue(shop_id: auth.ShopId) -> list[dict]:
    """
    Every category (even empty ones) with all its products, available or not.
    Each product also gets its Hinglish search keywords, for the search box.
    """
    return [
        {
            **category,
            "static_image_url": static_image_url("category", category["name"]),
            "products": [
                {
                    **p,
                    # The shopkeeper sees the switch they set; sold_out is true when the stock count reached 0
                    "is_available": p["switched_on"],
                    "sold_out": p["stock_quantity"] is not None and p["stock_quantity"] <= 0,
                    "keywords": product_keywords(p),
                    "static_image_url": static_image_url("product", p["name"]),
                }
                for p in category["products"]
            ],
        }
        for category in db.get_catalogue(shop_id)
    ]


@admin_shop_router.post("/api/admin/categories")
def create_category(request: CategoryCreate, shop_id: auth.ShopId) -> dict:
    """Adds a category at the end of the list."""
    try:
        return db.add_category(shop_id, request.name, request.emoji)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="A category with this name already exists.")


@admin_shop_router.patch("/api/admin/categories/{category_id}")
def edit_category(category_id: int, request: CategoryUpdate, shop_id: auth.ShopId) -> dict:
    """Renames a category and/or changes its emoji."""
    changes = _clean_changes(request.model_dump(exclude_unset=True))
    try:
        category = db.update_category(shop_id, category_id, changes)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="A category with this name already exists.")
    if category is None:
        raise _not_found("Category")
    return category


@admin_shop_router.post("/api/admin/categories/{category_id}/move")
def move_category(category_id: int, request: MoveRequest, shop_id: auth.ShopId) -> dict:
    """Moves a category one place up or down."""
    if not db.move_category(shop_id, category_id, request.direction):
        raise _not_found("Category")
    return {"ok": True}


@admin_shop_router.delete("/api/admin/categories/{category_id}")
def remove_category(category_id: int, shop_id: auth.ShopId) -> dict:
    """Deletes a category, but only when it has no products (409 otherwise)."""
    outcome = db.delete_category(shop_id, category_id)
    if outcome == "not_found":
        raise _not_found("Category")
    if outcome == "has_products":
        raise HTTPException(status_code=409, detail="Move or delete the products in this category first.")
    return {"ok": True}


@admin_shop_router.post("/api/admin/products")
def create_product(request: ProductCreate, shop_id: auth.ShopId) -> dict:
    """Adds a product at the end of its category."""
    product = db.add_product(shop_id, request.category_id, request.name, request.price, request.unit, request.stock_quantity)
    if product is None:
        raise _not_found("Category")
    return product


@admin_shop_router.patch("/api/admin/products/{product_id}")
def edit_product(product_id: int, request: ProductUpdate, shop_id: auth.ShopId) -> dict:
    """Changes the name, price, unit, stock or category of a product."""
    changes = _clean_changes(request.model_dump(exclude_unset=True))
    # The new category must be one of THIS shop's categories
    if "category_id" in changes and not any(c["id"] == changes["category_id"] for c in db.list_categories(shop_id)):
        raise _not_found("Category")
    product = db.update_product(shop_id, product_id, changes)
    if product is None:
        raise _not_found("Product")
    return product


@admin_shop_router.post("/api/admin/products/{product_id}/move")
def move_product(product_id: int, request: MoveRequest, shop_id: auth.ShopId) -> dict:
    """Moves a product one place up or down inside its category."""
    if not db.move_product(shop_id, product_id, request.direction):
        raise _not_found("Product")
    return {"ok": True}


@admin_shop_router.delete("/api/admin/products/{product_id}")
def remove_product(product_id: int, shop_id: auth.ShopId) -> dict:
    """Deletes a product. Old orders keep their own copy of its name and price."""
    if not db.delete_product(shop_id, product_id):
        raise _not_found("Product")
    return {"ok": True}


# ======================================================================
# Admin: product and category photos
# ======================================================================
def _image_error(error: ImageRejected) -> JSONResponse:
    """The answer for a photo that cannot be used (too_large 413, bad_type 415, corrupt 422)."""
    return _error(error.status, error.code)


def _pexels_error(error: Exception) -> JSONResponse:
    """Turns a Pexels problem into a short code the website can explain."""
    if isinstance(error, pexels.PexelsNotConfigured):
        return _error(503, "pexels_not_configured")
    code = getattr(error, "code", "unavailable")
    status = {"bad_key": 503, "rate_limited": 429, "not_found": 404}.get(code, 502)
    return _error(status, f"pexels_{code}")


def _upload_photo(shop_id: int, kind: str, item_id: int, file: UploadFile) -> JSONResponse:
    """Checks, resizes and saves an uploaded photo for a product or category."""
    data = file.file.read(MAX_UPLOAD_BYTES + 1)  # one byte more than allowed is enough to notice
    try:
        validate_upload(file.content_type, len(data))
        photo = process_image(data)
    except ImageRejected as error:
        return _image_error(error)
    image_id = db.attach_image(shop_id, kind, item_id, photo.data, photo.content_type, photo.width, photo.height, "upload")
    if image_id is None:
        raise _not_found("Product" if kind == "product" else "Category")
    return JSONResponse({"image_id": image_id})


def _use_pexels_photo(shop_id: int, kind: str, item_id: int, photo_id: int) -> JSONResponse:
    """
    Downloads the Pexels photo with this id and saves it for a product or category,
    with the photographer's credit. The photo address comes from Pexels itself,
    never from the browser.
    """
    try:
        photo = pexels.get_photo(photo_id)
        photo_bytes = pexels.download_photo(photo)
        processed = process_image(photo_bytes)
    except (pexels.PexelsNotConfigured, pexels.PexelsError) as error:
        return _pexels_error(error)
    except ImageRejected as error:
        return _image_error(error)
    image_id = db.attach_image(
        shop_id, kind, item_id, processed.data, processed.content_type, processed.width, processed.height,
        "pexels", photo["photographer"], photo["url"],
    )
    if image_id is None:
        raise _not_found("Product" if kind == "product" else "Category")
    return JSONResponse({"image_id": image_id})


class PexelsChoice(BaseModel):
    """The Pexels photo the shopkeeper picked (its Pexels id)."""

    photo_id: int = Field(ge=1)


def _ai_error(error: image_ai.AiImageError) -> JSONResponse:
    """Turns an AI picture problem into a short code the website can explain."""
    status = {"no_quota": 402, "rate_limited": 429, "bad_key": 503, "bad_request": 502}.get(error.code, 502)
    return _error(status, f"ai_{error.code}")


def _generate_ai_photo(shop_id: int, kind: str, item_id: int, name: str) -> JSONResponse:
    """
    Draws a picture for a product or category with the Gemini image model, in the
    shop's one style, and saves it with its prompt (so it can be drawn again).
    """
    prompt = image_ai.build_prompt(image_ai.subject_for(kind, name))
    try:
        picture = image_ai.generate_image(prompt)
        processed = process_image(picture)
    except image_ai.AiImageError as error:
        return _ai_error(error)
    except ImageRejected as error:
        return _image_error(error)
    image_id = db.attach_image(
        shop_id, kind, item_id, processed.data, processed.content_type, processed.width, processed.height, "ai",
        prompt=prompt,
    )
    if image_id is None:
        raise _not_found("Product" if kind == "product" else "Category")
    return JSONResponse({"image_id": image_id})


@admin_shop_router.post("/api/admin/products/{product_id}/image/ai")
def generate_product_photo(product_id: int, shop_id: auth.ShopId) -> JSONResponse:
    """Generate with AI: draws a picture for this product."""
    product = db.get_product(shop_id, product_id)
    if product is None:
        raise _not_found("Product")
    return _generate_ai_photo(shop_id, "product", product_id, product["name"])


@admin_shop_router.post("/api/admin/categories/{category_id}/image/ai")
def generate_category_photo(category_id: int, shop_id: auth.ShopId) -> JSONResponse:
    """Generate with AI: draws a picture for this category."""
    category = next((c for c in db.list_categories(shop_id) if c["id"] == category_id), None)
    if category is None:
        raise _not_found("Category")
    return _generate_ai_photo(shop_id, "category", category_id, category["name"])


@admin_shop_router.get("/api/admin/photos/search")
def search_free_photos(q: str, shop_id: auth.ShopId) -> JSONResponse:
    """
    "Find free photo": up to 9 Pexels photos for a search word, each with a small
    preview, the photographer and its Pexels page. 503 when no Pexels key is set.
    """
    query = " ".join(q.split())[:80]
    if not query:
        raise HTTPException(status_code=422, detail="Type what to search for.")
    try:
        found = pexels.search_photos(query, per_page=9, orientation="square")
        if len(found) < 3:  # few square photos: look at every shape
            found = pexels.search_photos(query, per_page=9)
    except (pexels.PexelsNotConfigured, pexels.PexelsError) as error:
        return _pexels_error(error)
    photos = [{"id": f["id"], "thumb": f["thumb"], "photographer": f["photographer"], "url": f["url"]} for f in found]
    return JSONResponse({"photos": photos})


@admin_shop_router.post("/api/admin/products/{product_id}/image")
def upload_product_photo(product_id: int, shop_id: auth.ShopId, file: UploadFile = File(...)) -> JSONResponse:
    """Uploads the shopkeeper's own photo of a product (JPEG, PNG or WebP, up to 5 MB)."""
    return _upload_photo(shop_id, "product", product_id, file)


@admin_shop_router.post("/api/admin/categories/{category_id}/image")
def upload_category_photo(category_id: int, shop_id: auth.ShopId, file: UploadFile = File(...)) -> JSONResponse:
    """Uploads the shopkeeper's own photo of a category."""
    return _upload_photo(shop_id, "category", category_id, file)


@admin_shop_router.post("/api/admin/products/{product_id}/image/pexels")
def pick_product_photo(product_id: int, choice: PexelsChoice, shop_id: auth.ShopId) -> JSONResponse:
    """Uses the chosen free Pexels photo for a product."""
    return _use_pexels_photo(shop_id, "product", product_id, choice.photo_id)


@admin_shop_router.post("/api/admin/categories/{category_id}/image/pexels")
def pick_category_photo(category_id: int, choice: PexelsChoice, shop_id: auth.ShopId) -> JSONResponse:
    """Uses the chosen free Pexels photo for a category."""
    return _use_pexels_photo(shop_id, "category", category_id, choice.photo_id)


@admin_shop_router.delete("/api/admin/products/{product_id}/image")
def remove_product_photo(product_id: int, shop_id: auth.ShopId) -> dict:
    """Removes a product's photo (the shop then shows a letter tile)."""
    if not db.remove_image(shop_id, "product", product_id):
        raise _not_found("Product")
    return {"ok": True}


@admin_shop_router.delete("/api/admin/categories/{category_id}/image")
def remove_category_photo(category_id: int, shop_id: auth.ShopId) -> dict:
    """Removes a category's photo."""
    if not db.remove_image(shop_id, "category", category_id):
        raise _not_found("Category")
    return {"ok": True}


# ======================================================================
# Admin: orders
# ======================================================================
@admin_shop_router.get("/api/admin/orders-summary")
def orders_summary(shop_id: auth.ShopId) -> dict:
    """How many orders are in each status. "new" drives the badge in the menu."""
    counts = db.count_orders_by_status(shop_id)
    return {status: counts.get(status, 0) for status in orders.ORDER_STATUSES}


@admin_shop_router.get("/api/admin/orders")
def list_orders(shop_id: auth.ShopId, status: str | None = None) -> list[dict]:
    """Orders newest first. Add ?status=new (or confirmed, delivered, cancelled) to filter."""
    if status is not None and status not in orders.ORDER_STATUSES:
        raise HTTPException(status_code=422, detail="Unknown status.")
    return db.list_orders(shop_id, status)


@admin_shop_router.get("/api/admin/orders/{order_id}")
def order_detail(order_id: int, shop_id: auth.ShopId) -> dict:
    """One order with its items."""
    order = db.get_order(shop_id, order_id)
    if order is None:
        raise _not_found("Order")
    return order


@admin_shop_router.patch("/api/admin/orders/{order_id}/status")
def change_order_status(order_id: int, request: StatusRequest, shop_id: auth.ShopId) -> dict:
    """Changes an order's status. Confirming an order takes its items off the stock (once)."""
    if not db.set_order_status(shop_id, order_id, request.status):
        raise _not_found("Order")
    return {"id": order_id, "status": request.status}


@admin_shop_router.post("/api/admin/orders/{order_id}/khata")
def add_order_to_khata(order_id: int, shop_id: auth.ShopId) -> dict:
    """Adds the order to the customer's khata as one udhaar entry (once only, 409 if repeated)."""
    try:
        return orders.add_order_to_khata(shop_id, order_id)
    except orders.OrderNotFound:
        raise _not_found("Order")
    except orders.KhataRefused as error:
        message = (
            "A cancelled order cannot be added to the khata."
            if error.reason == "cancelled"
            else "This order is already in the khata."
        )
        raise HTTPException(status_code=409, detail=message)
