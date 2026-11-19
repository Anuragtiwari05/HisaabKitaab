<div align="center">

# HisaabKitaab

**An online shop and an AI udhaar ledger for every kirana store.**

Customers order on WhatsApp in a minute. Shop owners keep their khata by typing in Hinglish, and the AI does the rest.

**[Live demo: hisaabkitaab-vmcz.onrender.com](https://hisaabkitaab-vmcz.onrender.com)**
&nbsp;|&nbsp; [Demo shop](https://hisaabkitaab-vmcz.onrender.com/s/sharma-kirana/)
&nbsp;|&nbsp; [Create your shop](https://hisaabkitaab-vmcz.onrender.com/owner/signup/)

</div>

> The demo runs on Render's free plan, so the first visit after a quiet period can take up to a minute to wake the server.

![The customer shop of Sharma Kirana Store: offer banners and photo tiles for every category](docs/screenshots/shop-home.png)

HisaabKitaab is a **platform for many shops**. Every shop owner creates an account, chooses a **Shop ID** (for example `sharma-kirana`) and gets a shop page at `/s/sharma-kirana/` with a link, a QR code and a printable poster to share. Customers browse by category, search in Hinglish, fill a cart and send the order to that shop on WhatsApp. The owner types messy notes such as "Sharma ji ko 2 kg dal udhaar, Gupta ne 500 diye", and the app keeps that shop's ledger, answers questions, prints bills and sends polite payment reminders, but only after the owner approves each one.

Each shop sees **only its own data**: customers, khata, products, orders, pictures, settings and password are kept apart by a `shop_id` on every table.

> Built as a LangChain + LangGraph project: structured output, an agent with tools, human in the loop approval, and persistent state in PostgreSQL.

## Contents

- [Screenshots](#screenshots)
- [The three sides of the app](#the-three-sides-of-the-app)
- [The problem](#the-problem)
- [Features](#features)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack) and [Project layout](#project-layout)
- [Getting started](#setup-on-windows-powershell): [environment variables](#environment-variables), [run in the terminal](#run-in-the-terminal), [run the website locally](#run-the-website-locally)
- [Many shops](#many-shops): [owner accounts](#owner-accounts), [sharing your shop](#sharing-your-shop), [stock](#stock), [moving from the one shop version](#moving-from-the-one-shop-version)
- [Online shop](#online-shop), [products and prices](#managing-products-and-prices), [orders and the khata](#orders-and-the-khata)
- [Login and security](#login-and-security) and [database tables](#database-tables)
- [WhatsApp message formats](#whatsapp-message-formats) and [customer bills](#customer-bills)
- [API](#api)
- [Evals and tests](#evals-and-tests)
- [Deploy on Render](#deploy-on-render-one-service)
- [Known limitations](#known-limitations)

## Screenshots

| Customer checkout | The order the shop receives on WhatsApp |
| --- | --- |
| ![Checkout page with the order summary and a free delivery progress bar](docs/screenshots/checkout.png) | ![WhatsApp message with the numbered items and the total](docs/screenshots/whatsapp-order.png) |

| Orders page for the owner |
| --- |
| ![Orders table with order number, phone, items, total, time and status](docs/screenshots/orders.png) |

| Dashboard: khata and orders |
| --- |
| ![Dashboard with total udhaar outstanding, daily bar and line charts, and an orders per day graph](docs/screenshots/dashboard.png) |

| Customer bill | The bill on WhatsApp |
| --- | --- |
| ![Invoice with purchases per day, payments, previous balance and balance due](docs/screenshots/invoice.png) | ![WhatsApp bill message with a link to the full bill](docs/screenshots/whatsapp-bill.png) |

_Customer names, phone numbers and addresses in these screenshots are hidden._

## The three sides of the app

| Side | Address | Who | What |
| --- | --- | --- | --- |
| **Home** | `/` | Everyone | Sends you on by itself: a logged-in owner to the dashboard, a returning customer to the shop used last. A first-time visitor sees one card: "Login as customer" (type a Shop ID), with links "Login as shopkeeper" and "Sign up as shopkeeper". |
| **Customer shop** | `/s/<shop id>/` | Anyone, no login | Browse items by category, search (Hinglish works), fill a cart (one cart per shop), check out and send the order to that shop on WhatsApp. |
| **Owner panel** | `/admin` | The shop owner, Shop ID and password | The AI chat, Khata, Dashboard, Reminders, bills, Products (prices and stock), Orders, Share (link, QR code, poster) and Settings. |

## The problem

Many kirana shops still keep udhaar in a paper notebook. Entries are messy ("Sharma ji 2 kg dal aur 1 litre tel, baaki baad mein"), balances are added up by hand, and asking customers for money is awkward, so overdue amounts are forgotten. HisaabKitaab lets the shopkeeper write the way they speak:

1. **Ledger from messy notes.** "Sharma ji ko 2 kg dal udhaar, Gupta ne 500 diye" becomes clean credit and payment entries.
2. **Questions in plain language.** "Sharma ji ka kitna baaki hai?" or "Sabse zyada kiska baaki hai?"
3. **Polite reminders with approval.** The app finds customers who have not paid for a while, drafts a respectful WhatsApp message for each, waits for the shopkeeper to approve or reject every one, and only then sends.

The app never guesses money. If an amount is missing and cannot be found in the price list, it asks a question first.

## Features

- **Many shops in one app.** Sign up at `/owner/signup`, choose a Shop ID (checked live), and get 8 one-time recovery codes. Each shop has its own customers, khata, products, orders, pictures, settings and password. See "Many shops".
- **Share your shop.** `/admin/share` gives the shop link with a copy button, a QR code made in the browser, a PNG download, a printable A4 poster and a ready WhatsApp message.
- **Stock counts.** A product can have an optional stock quantity. It goes down once when an order is confirmed, comes back if the order is cancelled, and a product at 0 shows as out of stock. See "Stock".
- **Quick add.** Add 10 to 20 products at once on the Products page. A new shop gets a 3 step setup guide at `/admin/setup` (categories, products with photo and stock, share).
- **Online shop for customers.** Items grouped by category with a sticky category menu (a sidebar on wide screens, a row of chips on phones) that highlights the category you are looking at, a search box that understands Hinglish ("chawal" finds rice, "daal" finds dal), a cart that survives a page refresh, and a checkout that ends in a ready WhatsApp message to the shop. See "Online shop" below.
- **Products and prices page.** The shopkeeper edits names, units and prices in place, marks items out of stock with one tap, and adds, deletes, renames and reorders products and categories. The AI uses the same prices. See "Managing products and prices".
- **Orders page.** Incoming orders with status filters, the items and address of each order, a WhatsApp link to the customer, and an "Add to khata as udhaar" button. A red badge in the menu shows how many orders are new.
- **Shopkeeper login.** One password protects every private page and API route. See "Login and security".
- **Voice notes.** Tap the microphone in the chat, say the note in Hinglish (for example "Sharma ji ne 2 kilo dal aur 15 kilo chawal liye hain, jiska total bill 1500 rupaye bana hai"), tap again to stop. It is handled exactly like a typed message. See "Voice input" below.
- **Bills for every customer.** A "Generate Bill" button on every customer in Khata opens a professional invoice with one row per day, payments, the balance before the period, and the balance due. Print it (or save it as PDF) or share a short summary on WhatsApp. See "Customer bills" below.
- **Three languages.** A drop down at the very top of every page switches the whole website, and the assistant's replies, between English, Hindi and Marathi. The choice is remembered in the browser. You can still write your notes in English, Hindi, Marathi or Hinglish.
- **Dashboard charts.** A bar chart of udhaar given next to payments received for each day, and a line chart of how the total outstanding grows, with a 7, 14 or 30 day filter. Hover (or use the arrow keys) for exact numbers, or switch any chart to a table.
- **Customer overview.** Click a customer in Khata to see totals (udhaar given, paid, balance, number of entries), a day by day chart of their udhaar and payments, every entry with the balance after it, and their contact details (phone and address, both editable).
- **"Quick yellow" theme.** One look for the whole app, the customer shop and the shopkeeper pages: a bright yellow header, solid green buttons, white cards on a cool light page, rounded corners and the Inter font. Every colour pair was checked for contrast (WCAG AA). See "The theme" below. On phones the side bar becomes a tab bar and tables become lists.
- **AI pictures.** Every category and product gets a picture drawn by the Gemini image model in one shared style, with one script (`python -m app.generate_images`) and a **Generate with AI** button on the Products page. Image models need a paid Gemini plan. See "AI pictures".
- **Three languages on the shop.** The customer shop has a language switcher (English, Hindi, Marathi) in the header, with Hindi and Marathi product names and search that works in all of them. See "Languages on the shop".
- **Free delivery.** `FREE_DELIVERY_ABOVE` (default Rs. 99) drives the banner, the cart message ("Add Rs. 24 more for free delivery") and the checkout. See "Free delivery".
- **Real product photos.** Every product and category can have a photo: free photos from Pexels (found by a script or picked in the admin) or the shopkeeper's own upload. Photos are stored in the database. See "Product and category photos".
- **Orders graph.** The dashboard shows orders per day as a bar graph with stat cards. See "Dashboard".
- **Structured WhatsApp messages.** Bills, orders and reminders share one clean layout with bold headings and totals, and a bill can be opened from a public read only link. See "WhatsApp message formats".

## How it works

### The platform

```mermaid
flowchart LR
    HOME["Home /<br/>owner, last shop, or one card"]

    subgraph CUSTOMER["Customer side (no login)"]
        SHOPPAGE["/s/shop-id/<br/>one page for every Shop ID"] --> CART["Cart (one per shop,<br/>saved in the browser)"]
        CART --> CHECKOUT["Checkout form"]
    end
    HOME -- "Shop ID, or the shop used last" --> SHOPPAGE
    SHOPPAGE -- "GET /api/shops/{slug}/catalogue" --> CATALOGUE
    CHECKOUT -- "POST /api/shops/{slug}/orders<br/>(product ids and quantities only)" --> PRICE

    subgraph OWNER["Owner side (/admin, session cookie holds the shop_id)"]
        SIGNUP["/owner/signup<br/>Shop ID + 8 recovery codes"] --> COOKIE
        LOGIN["/owner/login<br/>Shop ID + password"] --> COOKIE["Signed cookie<br/>7 days, HTTP only"]
        FORGOT["/owner/forgot<br/>one-time recovery code"] --> COOKIE
        COOKIE --> PANEL["Chat, Khata, Dashboard,<br/>Reminders, Bills"]
        COOKIE --> PRODUCTS["Products<br/>prices, stock, quick add"]
        COOKIE --> ORDERPAGE["Orders"]
        COOKIE --> SHARE["Share: link, QR, poster<br/>Settings, password"]
    end
    HOME -- "Login as shopkeeper" --> LOGIN
    HOME -- "Sign up as shopkeeper" --> SIGNUP
    SIGNUP -- "after the recovery codes" --> SETUP["/admin/setup<br/>3 step guide"]
    SETUP --> COOKIE

    subgraph DB["One PostgreSQL database, every table has shop_id"]
        SHOPS[("shops<br/>slug, name, WhatsApp, password hash,<br/>free delivery, overdue days")]
        CODES[("shop_recovery_codes<br/>hashed")]
        CATALOGUE[("categories, products,<br/>product_images")]
        ORDERS[("orders, order_items")]
        KHATA[("customers, transactions,<br/>reminders")]
    end
    COOKIE -. "shop_id from the cookie only,<br/>never from the request" .-> DB
    PRICE["Server prices the cart from<br/>THIS shop's products"] --> ORDERS
    CATALOGUE --> PRICE
    PRICE --> WA([WhatsApp message to the<br/>shop's own number])

    PRODUCTS --> CATALOGUE
    ORDERPAGE -- "confirm: stock goes down once<br/>cancel: stock comes back" --> CATALOGUE
    ORDERPAGE -- "Add to khata as udhaar<br/>(once per order)" --> KHATA
    PANEL --> AI["AI chat thread '<shop_id>:<thread>'<br/>tools read the shop from the run settings"]
    AI --> KHATA
    CATALOGUE -- "same prices" --> AI

    subgraph BILLS["Bills"]
        BILLPAGE["Bill page"] --> TOKEN["Signed 30 day token<br/>shop, customer, date range"]
        TOKEN --> PUBLICBILL["/bill/?t=... public, read only"]
    end
    KHATA --> BILLPAGE
```

### The AI graph

The whole shopkeeper chat is one LangGraph graph. Steps that need language skills use Gemini; everything that touches money is plain Python.

```mermaid
flowchart TD
    TYPED([Typed message]) --> understand
    VOICE([Voice note]) --> STT["speech to text<br/>Sarvam, Gemini fallback"] --> understand
    understand{{"understand<br/>(intent)"}}

    understand -- add_entry --> extract_entries
    extract_entries --> prices["fill missing amounts<br/>shop products first,<br/>built-in list second"] --> check_entries
    check_entries{{"something missing?"}}
    check_entries -- yes --> ask_clarification --> END1([Question to shopkeeper])
    check_entries -- no --> save_entries --> END2([Updated balances])

    understand -- ask_question --> answer_agent
    answer_agent{{"tool call?"}}
    answer_agent -- yes --> tools --> answer_agent
    answer_agent -- no --> END3([Answer])

    understand -- update_phone --> update_phone --> END4([Phone saved])

    understand -- send_reminders --> find_overdue
    find_overdue{{"anyone overdue?"}}
    find_overdue -- no --> END5(["No pending reminders today"])
    find_overdue -- yes --> draft_reminders --> approval
    approval[["approval<br/>PAUSES (interrupt)"]] -- "Command(resume=decisions)" --> send_whatsapp --> END6([Result and wa.me links])

    understand -- unclear --> unclear --> END7([Help text])
```

| Node | Type | Job |
| --- | --- | --- |
| `understand` | AI (structured output) | Picks the intent. Also notices when a message is the **answer** to an earlier clarification question. |
| `extract_entries` | AI (structured output), then plain Python for prices | Turns Hinglish into entries: customer, credit or payment, items, quantity, amount, phone. Missing amounts are looked up in the price list. |
| `check_entries` | plain Python | If any amount is unknown or something is unclear, sets a question and keeps the entries in `pending_entries`. |
| `ask_clarification` | plain Python | Returns that question as the reply. |
| `save_entries` | plain Python | Creates new customers, saves transactions, replies with updated balances. |
| `answer_agent` + `tools` | AI with tools | Agent loop with `get_balance`, `get_top_dues`, `get_history`, `get_overdue`. Loops until the model stops calling tools. |
| `update_phone` | AI + plain Python | Reads the number, validates it (10 digits starting with 6 to 9), stores it as `91XXXXXXXXXX`. |
| `find_overdue` | plain Python | Customers who owe money and have not paid for `OVERDUE_DAYS`. |
| `draft_reminders` | AI | One short, respectful Hinglish message per customer, saved as a draft, with a `wa.me` link. Customers without a valid phone are skipped and mentioned. |
| `approval` | human in the loop | `interrupt()` pauses the graph and returns the drafts. Resumed with `Command(resume=decisions)`. |
| `send_whatsapp` | plain Python | Sends **approved** reminders only, then updates each status. |

The graph state is saved in PostgreSQL with `PostgresSaver`, keyed by a `thread_id`. A paused approval and a half finished clarification both survive a server restart.

## Tech stack

- **Backend:** Python 3.12+, LangChain, LangGraph, `langchain-google-genai` (Gemini), FastAPI, uvicorn
- **Database:** Neon PostgreSQL with `psycopg` 3 and a small connection pool (ledger tables, shop tables and LangGraph checkpoints)
- **Login:** a signed, HTTP-only cookie made with `itsdangerous`
- **Frontend:** Next.js (static export), TypeScript, Tailwind CSS, Inter font (`next/font`), `lucide-react` icons, hand drawn SVG charts (no chart library)
- **Photos:** Pillow (resize and WebP), Pexels API (free stock photos)
- **Tracing (optional):** Langfuse
- **WhatsApp:** `wa.me` links, or the WhatsApp Cloud API with an approved template
- **Tests:** pytest

## Project layout

```text
app/
  config.py       platform settings from .env (fails fast if a key is missing); shop settings are in the database
  database.py     tables and SQL functions (balances are always calculated)
  schemas.py      Pydantic models the AI fills in
  state.py        the graph state
  prices.py       prices for the AI: shop products first, built-in list second; Hinglish matching and search
  auth.py         owner session: signed cookie that holds the shop_id, the ShopId dependency, rate limiters
  shops.py        Shop ID rules, form checks, argon2 password and recovery code hashing
  owner_api.py    routes: sign up, live Shop ID check, login, logout, forgot password, settings
  migrate_multishop.py  the one-time move from the one-shop database (python -m app.migrate_multishop)
  cli.py          the --shop option shared by the scripts
  orders.py       order rules: check the form, price the cart, WhatsApp message, add to khata
  messages.py     every WhatsApp message in one place: bill, order, reminder
  bill_links.py   the signed public bill link (30 days, one shop, one customer and one date range)
  images.py       photo checks, resize to 600 x 600 and conversion to WebP
  pexels.py       the Pexels API: search, read one photo, download
  fetch_images.py script that fills in missing product and category photos from Pexels
  image_ai.py     Gemini image model: the shared style prompt, a subject for every item, reading the answer
  generate_images.py script that draws every missing category and product picture with AI
  translate_catalogue.py script that writes Hindi and Marathi names with Gemini
  delivery.py     the free delivery rule (one place)
  shop_api.py     routes of the shop: public catalogue and orders, admin products and orders
  i18n.py         every fixed reply in English, Hindi and Marathi
  stats.py        numbers behind the charts (daily series, customer overview)
  speech.py       voice note to text: Sarvam first, Gemini as the fallback
  billing.py      the bill: rows per day, payments, previous balance, totals
  tools.py        ledger tools for the agent
  nodes.py        every graph step
  graph.py        nodes, edges and routing functions
  service.py      chat() and resume(), PostgreSQL checkpointer
  whatsapp.py     phone validation, wa.me links, Cloud API sending
  tracing.py      optional Langfuse
  api.py          FastAPI endpoints: login, private routes, chat (and serves frontend/out)
main.py           terminal chat
evals/            25 Hinglish test messages and the scorer
tests/            pytest tests for the pure Python parts
frontend/         Next.js website
  app/page.tsx                     the home page (customer or owner)
  app/s/page.tsx                   the customer shop, for every /s/<shop id>/
  app/owner/                       sign up, login, forgot password
  app/admin/login/                 old address, redirects to /owner/login
  app/admin/(panel)/               every private page: chat, khata, dashboard, reminders, bill, products, orders, share, settings
  components/shop/                 the customer shop (categories, products, cart, checkout)
  lib/cart.ts                      the cart, one per shop, saved in the browser
  lib/recent-shops.ts              the shop used last and the last 5 shops, saved in the browser
Dockerfile, render.yaml, .dockerignore
```

## Setup on Windows (PowerShell)

You need Python 3.12 or newer, Node.js 20 or newer, a free [Neon](https://neon.tech) database and a [Gemini API key](https://aistudio.google.com/apikey).

```powershell
# 1. Create and activate a virtual environment, then install Python packages
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Create your settings file and fill in the values
Copy-Item .env.example .env
notepad .env

# 3. Install the frontend packages
cd frontend
npm install
cd ..
```

If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

The tables and the LangGraph checkpoint tables are created automatically on first start.

### Environment variables

Put these in `.env` (never commit this file). On Render they are set in the dashboard. The app refuses to start when `GEMINI_API_KEY`, `DATABASE_URL` or `SESSION_SECRET` is missing, and says which one.

**Only settings of the whole platform live here.** Everything about one shop (its name, WhatsApp number, address, phone, free delivery amount, overdue days and password) is saved in the `shops` table and edited by its owner on `/admin/settings`.

| Variable | Required | Meaning |
| --- | --- | --- |
| `GEMINI_API_KEY` | yes | Google Gemini API key |
| `DATABASE_URL` | yes | Neon connection string (`postgresql://...?sslmode=require`). On your own computer you may add a `hostaddr=` part to get around a DNS block; **never use it on Render** |
| `SESSION_SECRET` | yes | At least 16 random characters that sign the login cookie and the bill links. Create one with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `CHAT_MODEL` | no | Gemini model name (default `gemini-3.5-flash-lite`) |
| `IMAGE_MODEL` | no | Gemini image model for AI pictures (default `gemini-nano-banana-2.1`). Needs a paid Gemini plan |
| `PEXELS_API_KEY` | no | Free Pexels key (<https://www.pexels.com/api/>). Without it there is no "Find free photo" and no `app.fetch_images`; uploading photos still works |
| `SARVAM_API_KEY` | no | Sarvam AI key for voice notes. Without it, Gemini transcribes the audio instead |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_TEMPLATE_NAME`, `WHATSAPP_TEMPLATE_LANG` | no | WhatsApp Cloud API (without them you get `wa.me` links) |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | no | Turns on Langfuse tracing when both keys are set |

`SHOP_NAME`, `SHOP_WHATSAPP_NUMBER`, `SHOP_ADDRESS`, `SHOP_PHONE`, `FREE_DELIVERY_ABOVE`, `OVERDUE_DAYS` and `ADMIN_PASSWORD` are **not used any more**. They are read only once, by the migration (see "Moving from the one shop version").

## Run in the terminal

```powershell
python main.py
```

Try these, in order:

```text
You: Sharma ji ko 2 kg dal aur 1 kg shahad udhaar     (shahad has no price, so it asks the amount)
You: poora saman 520 ka tha                            (this answers the question)
You: Gupta ne 500 diye
You: Sharma ji ka kitna baaki hai?
You: sabse zyada kiska baaki hai?
You: Sharma ji ka number 9876543210 hai
You: reminders bhejo                                   (shows each draft, answer y or n)
```

`python main.py --shop my-shop-id` chats for another shop (the default is `sharma-kirana`), `python main.py --thread abc` uses another conversation id, and `python main.py --lang hi` answers in Hindi (`en` English, `mr` Marathi). The default conversation is called `terminal`, so it continues after a restart.

## Run the website locally

Open two PowerShell windows.

**Window 1, backend** (from the project folder, with the virtual environment active):

```powershell
uvicorn app.api:app --reload --port 8000
```

**Window 2, frontend with live reload:**

```powershell
cd frontend
npm run dev
```

Open <http://localhost:3000> for the home page and <http://localhost:3000/admin> for the owner panel (the shop pages at `/s/<shop id>/` need the one-service run below, because the backend serves them). In development the frontend calls `http://localhost:8000` (change it with `NEXT_PUBLIC_API_URL`, for example in `frontend/.env.local`). The backend allows CORS, including the login cookie, for ports 3000.

**One service, like production:** build the website once and let FastAPI serve it.

```powershell
cd frontend
npm run build
cd ..
uvicorn app.api:app --port 8000
```

Open <http://localhost:8000> for the home page, <http://localhost:8000/s/sharma-kirana/> for a shop and <http://localhost:8000/admin> for the owner panel. The backend serves `frontend/out` at `/` after all `/api` routes, and answers every `/s/<shop id>/` address with the same shop page (a static website cannot have one page per Shop ID).

## API

**Public** (no login):

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Health check |
| `GET /api/shops/{slug}` | The shop's public details (`name`, `address`, `phone`, `free_delivery_above`). `404` with `shop_not_found` |
| `GET /api/shops/{slug}/catalogue` | The shop name and every category that has products, each with `id`, `name`, `name_hi`, `name_mr` (null means: show English), `unit`, `price`, `is_available`, Hinglish search `keywords` and `image_id` (names and `image_id` also on categories), plus `pexels_credit` and the shop's `free_delivery_above` |
| `GET /api/images/{id}` | A product or category photo (WebP). Cache headers: `public, max-age=2592000, immutable` (30 days) and an `ETag`, so a browser that asks again gets a tiny `304` |
| `GET /api/public/bill?token=...` | The read only bill behind the "View full bill" link. `404` when the token is missing, edited or older than 30 days |
| `POST /api/shops/{slug}/orders` | Body `{items: [{product_id, quantity, expected_price?}], name, phone, address, landmark?, note?}`. Prices and the total are worked out by the server. Returns `{order_id, total, items, whatsapp_url}`. Errors: `422` with `field` (a wrong form field, or a quantity outside 1 to 50), `409` with `changes` (an item is out of stock, removed, or its price differs from `expected_price`; nothing is saved), `429` (too many orders) |
| `GET /api/owner/check-id?shop_id=...` | `{available, reason}` (`taken`, `too_short`, `too_long`, `invalid`, `reserved`) for the live Shop ID check |
| `POST /api/owner/signup` | Body `{shop_id, shop_name, owner_name, whatsapp_number, password, address?, phone?}`. Creates the shop, sets the login cookie and returns the shop and the 8 recovery codes (shown once). `422` with `{detail, field}`, `409` with `taken`, `429` |
| `POST /api/owner/login` | Body `{shop_id, password}`. Sets the login cookie. `401` `wrong_credentials`, `429` after too many tries |
| `POST /api/owner/logout` | Removes the login cookie |
| `POST /api/owner/recover` | Body `{shop_id, recovery_code, new_password}`. Uses the code once, sets the password and logs in. `401` `wrong_recovery`, `422`, `429` |
| `GET /api/admin/status` | `{logged_in, shop: {slug, name} or null}`, used by the login pages and the home page |

**Private** (every one answers `401` without a valid login cookie, and works only on the shop in that cookie):

| Method and path | Purpose |
| --- | --- |
| `GET /api/admin/session` | `200` with the shop when logged in, `401` otherwise |
| `GET /api/admin/shop`, `PATCH /api/admin/shop` | The shop's settings (and `recovery_codes_left`), and saving them. The Shop ID cannot be changed |
| `POST /api/admin/password` | Body `{current_password, new_password}` |
| `POST /api/admin/recovery-codes` | Body `{password}`. Makes 8 new codes, shown once; the old ones stop working |
| `POST /api/chat` | Body `{message, thread_id, language}` (`language` is `en`, `hi` or `mr`, default `en`). Returns `{reply, approval, sent_results}`. `approval` holds the drafts when the graph paused for approval, otherwise `null`. |
| `POST /api/reminders/decision` | Body `{thread_id, decisions: [{reminder_id, approved}], language}`. Resumes the paused graph. Anything not approved counts as rejected. Returns 409 if nothing is waiting. |
| `POST /api/voice` | Multipart form: `audio` (a recording, up to about 5 MB), `thread_id`, `language`. Answers with two JSON lines as the work finishes: the transcript, then the reply from the same graph as `/api/chat` |
| `GET /api/customers` | All customers with balance, phone, address and last payment, biggest balance first |
| `GET /api/customers/{name}` | One customer's overview: `summary`, `totals`, `daily` (udhaar and payments per day) and `history` (every entry with `balance_after`) |
| `GET /api/customers/{id}/bill` | `?start=YYYY-MM-DD&end=YYYY-MM-DD&language=en` (dates optional, no dates means the full history). Shop and customer details, bill number, the balance before the range, one purchase row per day, the payments and the totals, plus `share`: the public bill link, the ready-made WhatsApp text and the `wa.me` link (null without a valid phone) |
| `GET /api/stats/daily` | `?days=14` (7 to 90). Udhaar given, payments received and total outstanding for each day, for the dashboard charts |
| `GET /api/dues/top` | Customers who owe the most (`?limit=5`) |
| `GET /api/overdue` | Overdue customers with `days_overdue` |
| `GET /api/reminders` | Reminder history with status |
| `PUT /api/customers/{id}/phone` | Body `{phone}`. Validates and stores `91XXXXXXXXXX` |
| `PUT /api/customers/{id}/address` | Body `{address}` (up to 300 characters, empty clears it) |
| `GET /api/admin/catalogue` | Every category (even empty ones) with all its products, available or not |
| `POST /api/admin/categories`, `PATCH` and `DELETE /api/admin/categories/{id}`, `POST .../{id}/move` | Add, rename, delete (`409` while it still has products), move up or down |
| `POST /api/admin/products`, `PATCH` and `DELETE /api/admin/products/{id}`, `POST .../{id}/move` | Add, change name, price, unit, stock or category, delete, move up or down inside the category |
| `GET /api/admin/orders` | `?status=new` (or `confirmed`, `delivered`, `cancelled`). Newest first, with `item_count` |
| `GET /api/admin/orders/{id}` | One order with its items |
| `PATCH /api/admin/orders/{id}/status` | Body `{status}` |
| `POST /api/admin/orders/{id}/khata` | Adds the order to the khata as one udhaar entry. `409` when it is already there or the order is cancelled |
| `GET /api/admin/orders-summary` | How many orders are in each status (the red badge) |
| `GET /api/admin/stats/orders` | `?days=14` (7 to 90). Orders per day (`orders` and `value`, by Indian date, cancelled orders left out) and the stat cards (`orders`, `total_value`, `average_value`, `new_orders`) |
| `POST /api/admin/products/{id}/image`, `POST /api/admin/categories/{id}/image` | Multipart `file`: the shopkeeper's own photo (JPEG, PNG or WebP, up to 5 MB). Answers `{image_id}`; `415` wrong type, `413` too big, `422` not a readable picture |
| `DELETE` the same two paths | Remove the photo |
| `POST /api/admin/products/{id}/image/ai`, `POST /api/admin/categories/{id}/image/ai` | **Generate with AI**: draws the picture with the Gemini image model (up to about a minute) and stores it with its prompt. `402` with `ai_no_quota` on the free Gemini plan, `429` with `ai_rate_limited` |
| `PATCH /api/admin/products/{id}`, `PATCH /api/admin/categories/{id}` | Now also accept `name_hi` and `name_mr`. An empty text clears the translation |
| `GET /api/admin/photos/search` | `?q=toor dal`. Up to 9 Pexels photos (`id`, `thumb`, `photographer`, `url`). `503` with `pexels_not_configured` when no key is set |
| `POST .../image/pexels` on products and categories | Body `{photo_id}`. The server asks Pexels for that photo itself (it never downloads an address sent by the browser) and saves it with the photographer's credit |

The interactive API docs (`/docs`) are switched off, because they would list the private routes for everyone.

## Voice input

The shopkeeper can speak instead of typing. The microphone button sits next to the chat box: tap once to start, tap again to stop (it stops by itself after 30 seconds). While it works the chat shows "Sun raha hoon..." (the audio is sent and written down), then the words appear as the shopkeeper's message with a small microphone, then "Samajh raha hoon..." while the AI understands them, then the reply.

How it works:

1. The browser records with `MediaRecorder` and sends the audio to `POST /api/voice`. The server checks the type and size (about 5 MB at most) and keeps the audio **in memory only**: it is never saved to disk or to the database.
2. **Sarvam AI** writes the words down first. Sarvam is built for Indian languages and mixed Hinglish speech. The app calls `POST https://api.sarvam.ai/speech-to-text` with the `api-subscription-key` header, model `saaras:v3` and mode `translit`, which writes Hindi words in Roman letters (Hinglish). Sarvam's real-time API accepts up to 30 seconds of audio, which is why the website stops recording at 30 seconds.
3. If `SARVAM_API_KEY` is empty, or Sarvam fails or takes longer than 20 seconds, **Gemini** transcribes the audio instead (same `GEMINI_API_KEY` and `CHAT_MODEL`). The log says which provider was used. The speech provider can never break the app.
4. The words go into the **same graph** as a typed message, with the same `thread_id`, so clarification questions, checks and approvals all work unchanged. The transcription step is traced in Langfuse when Langfuse is on (the audio itself is never sent to Langfuse).

**Getting the Sarvam key:** create an account at [dashboard.sarvam.ai](https://dashboard.sarvam.ai), make an API key, and paste it into your `.env` file as `SARVAM_API_KEY=...`. On Render, set it in the dashboard. Restart the server afterwards.

Reading notes aloud also works the other way round: the **Read replies aloud** switch in the chat header uses the browser's built-in speech (an Indian English, Hindi or Marathi voice if the device has one). It is off by default and needs no key.

### How amounts are read from a note

- **One total for several items** ("2 kilo dal aur 15 kilo chawal, total 1500") becomes ONE credit of Rs. 1,500 with the items "dal 2 kg, chawal 15 kg". The total is never split over the items and the price list is not used.
- **A separate amount for each item** stays as separate entries.
- **No amount at all:** the prices are used (the shop's own products first, then the built-in price list), and the reply says so. If an item is not found, the app asks a question. Money is never guessed.
- Filler words and repetition in spoken notes ("haan", "matlab", "accha", "toh", a number said twice) are ignored.

## Many shops

HisaabKitaab keeps every shop in **one database**. The `shops` table lists them (`slug` is the Shop ID), and every other table (`customers`, `transactions`, `reminders`, `categories`, `products`, `orders`, `order_items`, `product_images`) has a **`shop_id` column that is required** and indexed. Customer names and category names are unique **per shop** (two shops can both have a customer called Sharma).

How the separation is kept:

- **The shop comes from the login cookie only.** Every owner route takes `shop_id` from the signed session cookie. No route reads a shop id from the URL, the query or the body, so a request cannot ask for another shop's data. Ids of another shop (a customer, a product, an order, a picture) simply count as "not found".
- **Every database function takes `shop_id` as its first argument** and filters by it. Writes that point at a parent row (a transaction for a customer, a reminder, a product in a category) check that the parent belongs to the same shop.
- **Customers find a shop by its Shop ID** (`/api/shops/{slug}/...`). An order is priced from that shop's products only; a product id of another shop counts as removed.
- **The AI chat is per shop.** The saved conversation is named `<shop_id>:<thread id>`, the shop id is given to the graph and to the ledger tools through the run settings, and the model never sees or chooses it.
- **Bill links name their shop.** The signed token holds `shop_id`, the customer and the dates. Links made before this change have no shop and are treated as belonging to `sharma-kirana`.
- **Tests.** `tests/test_multishop.py` tests the routes with a fake database, and `tests/integration/test_multishop_db.py` tests the real SQL (see "Evals and tests").

### Owner accounts

| Step | What happens |
| --- | --- |
| **Sign up** `/owner/signup` | Shop name, owner name, WhatsApp number, optional address and phone, password (at least 8 characters) and a **Shop ID**: 3 to 30 characters, `a` to `z`, `0` to `9` and single hyphens, not starting or ending with a hyphen, not a word the app uses (`admin`, `api`, `owner`, ...). The box shows live whether it is free. The owner is logged in at once. |
| **Recovery codes** | Eight random one-time codes like `K7M2P-9QXWA` are shown **once**, with Copy and Download buttons. Only an argon2 hash of each is stored, so nobody (including us) can show them again. |
| **Login** `/owner/login` | Shop ID and password (argon2id). The cookie is signed with `SESSION_SECRET`, HTTP-only, `SameSite=Lax`, Secure on real domains, valid for 7 days. A wrong Shop ID and a wrong password give the same answer in the same time. |
| **Forgot password** `/owner/forgot` | Shop ID, one unused recovery code and a new password. A code works **once** (the database marks it in the same statement that checks it). Settings can make 8 new codes (asks for the password; the old codes stop working). |
| **Rate limits** | Login: 20 tries per 15 minutes per address and 10 per Shop ID. Forgot password: 10 per address and 5 per Shop ID. Sign up: 5 per hour per address. They live in memory and restart with the server. |
| **Settings** `/admin/settings` | Shop name, owner name, WhatsApp number, address, phone, free delivery amount, overdue days, change password, recovery codes. The Shop ID cannot be changed, because links and QR codes depend on it. |

### Sharing your shop

`/admin/share` shows the link `https://your-site/s/<shop id>/` with a Copy button, a QR code (made in the browser by the `qrcode` package), **Download PNG**, **Print poster** (a clean A4 page with the shop name, "Scan to order from us", the QR code, the link and the Shop ID) and **Share on WhatsApp** with a ready message in the owner's language.

### Customers and shops

- `/` decides where to send you, in this order: (1) `GET /api/admin/status` says an owner is logged in, so it opens `/admin/dashboard` (the cookie is HTTP only, so the page asks the server); (2) this browser has a shop used last, so it opens `/s/<that shop>/`; (3) otherwise it shows one card, **Login as customer** (type a Shop ID, checked with `GET /api/shops/{id}`; an unknown one shows "Shop not found"), with the links **Login as shopkeeper** and **Sign up as shopkeeper**. `/?change=1` (the **Change shop** button) skips (1) and (2) and keeps the card on screen, so there is no redirect loop.
- `/s/<shop id>/` is the customer shop. An unknown Shop ID shows **Shop not found** with a Shop ID box. The header has **Change shop** and **Shop login** (with that shop's Shop ID already filled in). Every shop has its own cart in the browser.

### Stock

A product has an optional **stock quantity** (empty means "not counted"). The customer cannot order more than is left. When the owner **confirms** an order (or marks it delivered) the quantities of the counted products go down **once**; **cancelling** a confirmed order puts them back. A product whose stock reaches 0 shows as out of stock to customers (the owner's own in-stock switch is left alone) and comes back when the owner adds stock. The stock never goes below 0.

### Moving from the one shop version

If you already used HisaabKitaab for one shop, run this **once**, with your old `.env` values still in place (`SHOP_NAME`, `SHOP_WHATSAPP_NUMBER`, `SHOP_ADDRESS`, `SHOP_PHONE`, `FREE_DELIVERY_ABOVE`, `OVERDUE_DAYS`, `ADMIN_PASSWORD`):

```powershell
python -m app.migrate_multishop --dry-run   # does everything, then cancels: shows what would move
python -m app.migrate_multishop             # does it
```

In **one transaction** (if anything fails, nothing changes) it creates the `shops` tables, adds `shop_id` to every table, creates the shop **`sharma-kirana`** from the old settings (the old `ADMIN_PASSWORD` becomes its argon2 password hash), gives it **all** existing rows, makes `shop_id` required, swaps the old "unique name" indexes for per-shop ones, and prints how many rows moved per table. It never deletes a row and never prints a password. Running it again moves nothing. Until it has run, the app refuses to start on an old database and says so. The shop gets no recovery codes (they cannot be shown twice); log in and make them on `/admin/settings`.

## Online shop

![The customer shop: offer banners, category tiles with photos, search and cart](docs/screenshots/shop-home.png)

The shop page (`/s/<shop id>/`) works like this:

1. **Browse.** A slim green header (shop name, a short line, search, cart button) is followed by **offer banners** (three flat colour strips: side by side on a computer, one at a time on a phone, rotating every 4 seconds and still when someone prefers less motion; the texts are in `components/shop/OfferBanners.tsx` for now) and a **Shop by category** grid of square photo tiles (4 per row on a phone, up to 8 on a computer). While browsing, categories also appear as a slim sticky rail on the left (computers) or a sticky row of chips with small round photos under the search bar (phones). The search bar stays stuck to the top on phones. Tapping a category scrolls smoothly to it, and the category you are looking at is highlighted while you scroll.
   Product cards have a square photo (or a letter tile when there is no photo), the name (2 lines at most), the unit in grey, the price in bold and an outlined **ADD** button. The grid is 2 cards per row on small phones, 3 on larger phones and tablets, 4 or 5 on computers. There are no emojis anywhere.
2. **Search.** Every word typed must be found in the item name, its category or its Hinglish keywords. "chawal" finds the rice items and "daal" finds the dal items. The keywords come from the same word lists as the AI price lookup (`app/prices.py`), so they stay in step.
3. **Cart.** "Add" turns into minus, quantity and plus. The most you can order of one item is 50. On phones an orange bar at the bottom shows "6 items, Rs. 395, View cart" and opens the cart as a sheet that slides up. On computers the cart button in the header opens a drawer from the right, so the products keep the whole width. The cart is saved in the browser (`localStorage`), but only product ids and quantities: prices are always read fresh from the shop. Items that are out of stock cannot be added, and an item that becomes unavailable is removed from a saved cart with a message.
4. **Checkout.** Name, phone (10 digits starting with 6 to 9) and full address are required. Landmark and note are optional. The form is checked in the browser and again on the server.
5. **Order on WhatsApp.** The browser sends only product ids, quantities and the form. The server then:
   - checks that every product exists and is available,
   - uses the **current database prices** and works out every line and the total (it never trusts the browser's prices),
   - saves the order and its items (with the name and price copied at that moment, so a later price change never changes an old order),
   - builds the message and a `wa.me` link to the shop's own WhatsApp number (from its settings).
   If an item became unavailable or a price changed since the customer added it, nothing is saved. The customer sees what changed, the cart is updated, and they press the button again.
6. **Thank you.** The browser opens the WhatsApp link, empties the cart and shows the order number with an "Open WhatsApp again" button (browsers sometimes block the window that opens by itself). The order reaches the shop when the customer presses send in WhatsApp.

The message is described under "WhatsApp message formats" below.

Limits against abuse: 5 orders per phone number per hour (counted in the database) and 20 orders per hour from one internet address.

## Managing products and prices

The **Products** page (`/admin/products`) is where prices are set.

- Change a name, unit or price in its row. It is saved when you leave the box or press Enter. A price must be a whole number of rupees, 1 or more.
- The switch next to each item marks it **In stock** or **Out of stock**. Out of stock items stay on the shop page, greyed out, and cannot be ordered.
- **Add product** form (category from a list or a new one, name, price, unit, optional stock, then a photo) and **Quick add** for 10 to 20 products at once. A search box, a category filter and the chips All / In stock / Out of stock / Low stock help in a long list. Stock is a big **[-] number [+]** stepper (the number can also be typed; it saves 0.6 seconds after the last tap, never goes below 0, and "Don't track stock" means not counted). A shop with no products sees **Set up step by step**, which opens the guide at `/admin/setup`: 1) create categories, 2) add products (category, name, price, unit, photo, stock; the form empties after every save and the list of added products grows), 3) share (link, QR code, **Go to dashboard**). "Skip setup" is on every step. The guide uses the normal category, product and photo endpoints; the shop always comes from the login cookie.
- Delete a product with the bin button (it asks first). Old orders keep their own copy of the name and price.
- Add, rename, reorder and delete categories. A category can only be deleted when it has no products.
- Tap the small picture at the start of a row (or of a category) to open the **photo box**: see "Product and category photos".
- The search box here understands Hinglish too.

The **AI uses the same prices.** When a note has items but no amount ("Sharma ji ko 2 kg dal udhaar"), `app/prices.py` looks in the products table first, matching Hinglish names and spelling mistakes ("daal", "chawal", "sabbun"). Only when no product matches does it use the small built-in price list. The reply still says when an amount came from a price list. Details:

- When a note says only "dal" or "rice", the **first matching product** (in the order on the Products page) is used. Use the arrows to choose which one is first.
- A pack size is understood: "500 g dal" costs half of "Toor dal, 1 kg", and "2 dozen ande" costs 24 pieces of "Eggs, 6 pieces". When a note matches a pack (for example "1 kg ghee" and a "Ghee, 1 kg" product exists), that pack is used.
- If a product matches but the unit does not fit (kg of eggs), the amount stays unknown and the app asks. It never falls back to a guess.
- A **new shop starts empty**. The starter catalogue of 60 items in 13 categories (`database.seed_catalogue(shop_id)`) is used by the evals and tests, and the shop `sharma-kirana` keeps the products it already had.

## Orders and the khata

![The Orders page with status badges](docs/screenshots/orders.png)

The **Orders** page (`/admin/orders`) lists orders newest first with filters (all, new, confirmed, delivered, cancelled) and the number in each. It refreshes by itself every 30 seconds. Tap an order to:

- see the items (with the price at order time), the address, the landmark and the note,
- change its status,
- open the customer's WhatsApp chat,
- **Add to khata as udhaar.** This finds the customer by name (ignoring capitals), or creates them with the order's phone and address. Then it saves ONE credit entry for the order total, with all items listed and the order number. Saved details of an existing customer are never overwritten, only filled in when empty. The database marks the order in the same step that checks it, so it can never be added twice, even with two quick taps. A cancelled order cannot be added.

The same count of new orders shows as a badge in the menu and as a box on the Dashboard.

## Login and security

- Every `/admin` page and every private API route needs the owner login. Open an admin page while logged out and you are sent to `/owner/login`. The pages themselves are plain files with no data in them; all data comes from the API, which answers `401` without a valid cookie. The home page, the shop pages, the catalogue, `POST /api/shops/{slug}/orders`, the owner sign up, login and forgot password routes and `/api/health` stay open.
- Passwords and recovery codes are hashed with **argon2id** (`argon2-cffi`, the OWASP minimum settings). Only hashes are stored. Checking an unknown Shop ID takes as long as checking a real one.
- The cookie is **signed** with `SESSION_SECRET` and contains only the `shop_id`, **HTTP-only**, `SameSite=Lax`, **Secure** on every real domain (only plain `localhost` is exempt) and valid for 7 days. Changing `SESSION_SECRET` logs everyone out and stops old bill links. **Log out** removes the cookie.
- The rate limits are listed under "Owner accounts". They live in memory and restart with the server.

## Database tables

| Table | Columns |
| --- | --- |
| `shops` | `id`, `slug` (the Shop ID, unique), `name`, `owner_name`, `whatsapp_number`, `address`, `phone`, `free_delivery_above` (rupees, 0 = no offer), `overdue_days`, `password_hash` (argon2), `created_at` |
| `shop_recovery_codes` | `id`, `shop_id`, `code_hash` (argon2), `used_at`, `created_at` |
| `customers` | `id`, `shop_id`, `name` (unique per shop, ignoring capitals), `phone`, `address`, `created_at` |
| `transactions` | `id`, `shop_id`, `customer_id`, `type` (`credit` or `payment`), `amount`, `items`, `created_at` |
| `reminders` | `id`, `shop_id`, `customer_id`, `message`, `status`, `created_at`, `sent_at` |
| `categories` | `id`, `shop_id`, `name` (unique per shop), `name_hi`, `name_mr`, `emoji`, `sort_order`, `image_id`, `created_at` |
| `products` | `id`, `shop_id`, `category_id`, `name`, `name_hi`, `name_mr`, `price` (whole rupees, above 0), `unit`, `is_available`, `stock_quantity` (empty = not counted), `sort_order`, `image_id`, `created_at` |
| `orders` | `id`, `shop_id`, `customer_name`, `customer_phone`, `address`, `landmark`, `note`, `total`, `status`, `created_at`, `khata_added_at`, `khata_transaction_id`, `stock_deducted_at` |
| `order_items` | `id`, `shop_id`, `order_id`, `product_id`, `product_name`, `unit`, `price`, `quantity`, `line_total` (name and price are copied at order time) |
| `product_images` | `id`, `shop_id`, `data` (WebP as `bytea`), `content_type`, `width`, `height`, `source` (`pexels`, `upload` or `ai`), `photographer`, `source_url`, `prompt`, `created_at` |

`shop_id` is required (`NOT NULL`, a foreign key to `shops`) and indexed on every shop table. `init_db()` only ever adds tables, columns and indexes. Nothing is dropped or renamed except the two old global unique indexes, which the migration replaces by per-shop ones. A photo row that no product or category uses any more is deleted together with its last user.

## The theme

The look of the whole app, shop and admin, is the **Quick yellow** theme: fast, bright and energetic. Every colour is defined once, in `frontend/app/globals.css`, as a token (Tailwind turns each into classes such as `bg-primary`), and the components use only those tokens:

| Token | Colour | Used for |
| --- | --- | --- |
| `primary` / `on-primary` | `#F8CB46` / `#1F1F1F` | header, banners, selected chips and menu item / the text on yellow |
| `yellow-light` | `#FFF6D6` | soft tiles, picture backgrounds, selected rows |
| `action` / `action-dark` | `#0C831F` / `#0A6B19` | ADD button border, steppers, cart bar, checkout, main buttons / hover (text on green is white) |
| `canvas`, `surface`, `line` | `#F4F6FB`, `#FFFFFF`, `#E8E8E8` | page background, cards, card borders |
| `ink`, `muted` | `#1F1F1F`, `#666666` | main and secondary text |
| `credit` / `payment` | `#D93025` / `#0C831F` | udhaar given and amount due / payment received, the same in every chart, amount and tag |
| `orders` / `orders-outline` | `#F2B705` / `#C99400` | the orders bars, drawn with the darker outline so yellow stays readable on white |

Contrast rules (WCAG AA is 4.5 to 1 for text), checked with a script: dark text on yellow 10.7, white on green 4.9 (6.7 on the hover green), green text on white 4.9, `muted` on the page 5.3, `credit` on white 4.8, `payment` on white 4.9. **White text is never put on yellow**, and the grey `muted` text is never put on solid yellow (it only reaches 3.7 there), so the delivery line in the yellow header uses the dark text colour. The soft red and soft green backgrounds are very light so the red and green text on them also passes. Input and button borders are `#8F8F8F` (3.2 to 1) so they are clearly visible.

The **ADD** button is white with a green border and green text; once an item is added it becomes a solid green stepper. The mobile cart bar and the checkout buttons are solid green. The admin side bar is charcoal with a yellow active item. All charts use the money colours above.

Text is Inter plus Noto Sans Devanagari for Hindi and Marathi (both loaded with `next/font`, so they are saved with the site and customers send no request to Google), at least 16px for body text. Icons are from `lucide-react`; `components/Icons.tsx` keeps the short names the code uses. There are no emojis in the interface. Corners are rounded, buttons have a soft press effect, and loading placeholders have the same shape as the cards they stand for.

### Layout, depth and motion

**One frame for every page** (`frontend/components/layout.tsx`): `PageContainer` is the one centred column (16px side gaps on phones, 24 on tablets, 32 on computers; widths `wide`, `default`, `narrow`, `form`), `SiteHeader` is the 64px yellow bar for pages without a side bar, `FormCard` is the single centred card for a form, `FormField` and `inputClass` give every text box the same 48px height. `Card` and `PageTitle` (in `components/ui.tsx`) are the white card and the page title, the same size and place on every page. Spacing uses only Tailwind's 4, 8, 12, 16, 24 and 32 pixel steps.

**Depth and warmth:** new tokens in `globals.css` (`cream`, `hero-from/via/to`, `section`, `shadow-card`, `shadow-card-hover`, `shadow-header`). Cards have a soft shadow, `lift` raises a clickable card (the bigger shadow only fades in), `bg-hero` is the yellow-to-cream gradient for banners (dark or grey text only), and `bg-hero-soft` is the paler one for areas with red or green text (4.5 to 1 or more). Red and green stay the money colours (and errors).

**Motion** (`components/motion.tsx`, no library): `<Reveal>` fades and slides an element in once when it scrolls into view (`from` left, right or bottom, `stagger()` for a row), `<CountUp>` counts a number up once (the dashboard totals). Only transform and opacity move, each animation takes 200 to 500 ms, dialogs, drawers and the cart slide or fade in. With `prefers-reduced-motion` everything is shown at once. Content is never stuck hidden: with JavaScript off nothing is hidden (the hiding rule needs the `js` class that `layout.tsx` adds), the page shows everything if it has not started after 3 seconds (`hk-failsafe`), and also if the browser's IntersectionObserver never answers. Printing shows everything.

## Product and category photos

Photos are never taken from Google Images or any other website. Only two sources are used:

1. **Pexels** (<https://www.pexels.com>), whose photos are free to use under the Pexels licence. The Pexels API asks apps to credit the photographers and to link to Pexels, so the credit (photographer and Pexels page) is stored with every photo, shown in the admin ("Photo: Asha Rao on Pexels"), and the shop footer links to Pexels ("Photos provided by Pexels") whenever a Pexels photo is shown. Read the current terms at <https://www.pexels.com/api/documentation/> and <https://www.pexels.com/license/>.
2. **The shopkeeper's own photos**, uploaded on the Products page.

**How a photo is stored.** Every photo, from either source, is checked and turned into a small WebP by `app/images.py` (Pillow): only JPEG, PNG and WebP are accepted, at most 5 MB before resizing, the file must really decode as a picture (the file name and the type the browser claims are not trusted), phone photos are turned upright, transparent ones are put on white, and the result fits inside 600 x 600 pixels (the shape is kept; a photo is never made bigger). The WebP bytes go into the `product_images` table in the database, **not** on disk, because the disk of the host (Render) is wiped on every restart. `GET /api/images/{id}` serves them with `Cache-Control: public, max-age=2592000, immutable` and an `ETag`.

**Fill in photos with Pexels.** Put your key in `.env` as `PEXELS_API_KEY`, then:

```powershell
python -m app.fetch_images                 # every product and category that has no photo yet
python -m app.fetch_images --limit 10      # a small first test
python -m app.fetch_images --product 12    # re-fetch one product (also replaces an existing photo)
python -m app.fetch_images --category 3    # re-fetch one category
python -m app.fetch_images --force         # replace every photo (even the shopkeeper's uploads)
```

It searches a clear English phrase for each item (for example "toor dal pigeon peas lentils bowl", "basmati rice grains bowl", "potato vegetable"; the phrases are in `app/fetch_images.py`, and an item that is not in the list is searched by its name), prefers square photos of the raw ingredient or a plain item, and skips any photo whose description mentions a logo, brand, sign, billboard or advert. Packaged items use generic terms ("potato chips bowl", "biscuits plate", "cold drink glass"). It is safe to run many times (it only fills what is missing) and it pauses between items, because Pexels allows 200 requests per hour; when Pexels answers "too many requests" the script stops and you run it again later.

**Admin.** On `/admin/products` tap the small picture in a product row or a category header. The photo box offers **Upload photo** (on a phone this opens the camera or the gallery), **Find free photo** (searches Pexels for the product name and shows up to 9 photos, tap one to use it) and **Remove photo**. Without a Pexels key, "Find free photo" says how to turn it on and uploads still work.

**The images folder.** Pictures can also be plain files in the website: `frontend/public/images/categories/<name>.webp` for a category and `frontend/public/images/products/<name>.webp` for a product, where `<name>` is the English name in lower case with dashes (`Chips and namkeen` is `chips-and-namkeen.webp`). The 13 categories ship with a picture this way (resized to at most 600 x 600 and saved as WebP; the links they came from are listed in `frontend/public/images/SOURCES.txt`). `app/static_images.py` finds the file and the catalogue hands its address to the website. A picture saved in the database (uploaded, drawn with AI or from Pexels) always wins over the file, so the shopkeeper can still replace any of them. Files in the repository are rebuilt into every deploy, so they survive Render restarts. **Licence note:** these 13 pictures came from stock, shop and search-result pages, not from a free-licence source. Two of them show brand logos (Lay's chips, Coca-Cola and other cold drinks). Before you run the shop publicly, make sure you have the right to use them, or replace them (drop a new file with the same name, upload a photo on the Products page, or use the Pexels or AI options).

**Fallback.** A product or category without a photo shows a clean tile with its first letter on the light yellow. If a photo cannot be loaded the same tile appears. The three sources of a picture are `ai`, `pexels` and `upload`; a new picture of any kind replaces the old one.

## AI pictures

Every category and product can have a picture drawn by the **Gemini image model**, all in one style so the shop looks designed:

> A clean, bright, flat 3D style illustration of *subject*, centered, soft natural lighting, plain very light cream background, no text, no letters, no brand names, no logos, no packaging labels, square, high quality, appetizing, suitable for a grocery app icon.

- **Model.** `IMAGE_MODEL` in `.env`, default `gemini-nano-banana-2.1` (the model the current Gemini documentation recommends for new projects; `gemini-3.1-flash-lite-image`, `gemini-3.1-flash-image` and `gemini-3-pro-image` also exist). The request follows the Gemini API documentation (<https://aistudio.google.com/docs/image-generation>): `POST https://generativelanguage.googleapis.com/v1beta/interactions` with the `x-goog-api-key` header and `{"model": ..., "input": <prompt>, "response_format": {"type": "image", "aspect_ratio": "1:1"}}`. The answer is read tolerantly (the docs do not show a raw example of it).
- **Subjects.** `app/image_ai.py` holds a clear English subject for each of the 13 categories and 60 starter products (for example "a small heap of yellow toor dal lentils and a bowl of dal"). Packaged items show the food or item, never a branded packet. A product the shopkeeper adds later gets a generic subject built from its name.
- **Pipeline.** The picture goes through the same pipeline as every photo: resized to fit 600 x 600, converted to WebP, stored in `product_images` with `source = 'ai'` and the **prompt** (so it can be drawn again), and linked with `image_id`.
- **Script.** Run from the project folder:

```powershell
python -m app.generate_images                  # every category and product without a picture
python -m app.generate_images --limit 5        # a cheap first test of 5 pictures
python -m app.generate_images --product 12     # draw product 12 again (replaces its picture)
python -m app.generate_images --category 3     # draw category 3 again
python -m app.generate_images --no-check       # skip the text and logo check
```

  It only fills what is missing, waits 3 seconds between requests, and retries politely when Google says "too many requests". It prints one line per item and a final count. Each picture is shown to a Gemini text model that answers "does this contain text, letters or logos?"; if so it is drawn again (up to 2 more times).
- **Admin.** On `/admin/products` the photo box has **Generate with AI** next to **Upload photo** and **Find free photo**, for products and categories. When a new product is added the page offers to draw its picture with one tap.
- **Cost.** Image models are paid: about **3.4 US cents (USD 0.0336) per picture** at the time of writing, so the 13 categories and 60 starter products cost about **2.5 US dollars**, plus any redraws. Check <https://aistudio.google.com/docs/pricing>. **The free Gemini plan allows no image requests at all** (Google answers "limit: 0 requests per day on Free Tier"). The script and the button then stop with a clear message: turn on billing for the key's project in Google AI Studio and run the script again.
- **Fallback.** If a picture cannot be made, the shop shows the letter tile.

## Languages on the shop

The customer shop has a language switcher in the header: **English, हिन्दी, मराठी**. It is the same switcher and the same translation table (`frontend/lib/i18n.ts`) as the admin pages, so there is one translation system for the whole app, and the choice is remembered in the browser (`localStorage`). The default is English, or Hindi when the browser language is Hindi.

- **All customer text is translated:** header, search placeholder, banners, section titles, ADD / View cart / Checkout, the cart, free delivery messages, checkout labels and errors, empty states and the thank you screen.
- **Names of categories and products.** Optional columns `name_hi` and `name_mr`. Fill them once with Gemini (the normal chat model, which also works on the free plan):

```powershell
python -m app.translate_catalogue          # only the names that are still missing
python -m app.translate_catalogue --force  # write every name again (replaces edits)
```

  It asks for the natural names people really say ("Toor dal" as "तूर दाल", "Basmati rice" as "बासमती चावल"). The names are machine written, so please read them once. The shopkeeper can edit them on `/admin/products` (the **अ** button on a product row, and the category edit form). **If a translation is missing or empty, the English name is shown.**
- **Search works in every language.** A word typed must be found in the English, Hindi or Marathi name, the category names (in all three languages) or the Hinglish keywords, so "चावल", "तांदूळ", "chawal" and "rice" all find the rice items, whichever language the page shows. Hindi and Marathi letters keep their vowel signs (only ASCII punctuation is removed). The backend has the same rule (`search_products` in `app/prices.py`).
- **The WhatsApp order message to the shopkeeper always lists product names in English** (the shopkeeper's catalogue language), together with the customer's details, so it can always be read.
- **Fonts.** Noto Sans Devanagari is loaded beside Inter for Hindi and Marathi.

## Free delivery

The **free delivery amount** of a shop (default **99**, edited on `/admin/settings`, stored in `shops.free_delivery_above`) is the one number behind free delivery. The server sends it with the shop catalogue, and the website uses it for:

- the banner ("Free delivery above Rs. 99", in all three languages; with `0` the banner disappears),
- the cart and the checkout: a small progress message, "Add Rs. 24 more for free delivery", until the total reaches the amount, then "You get free delivery",
- the thank you screen.

The rule lives in one place on each side (`app/delivery.py` and `frontend/lib/delivery.ts`): an order of exactly the amount or more is free. Free delivery here is a message to the customer; the delivery itself is arranged on WhatsApp like the payment.

## Navbar buttons

The shop header has **Change shop** (back to the home page to type another Shop ID) and **Shop login** on the right (icon-only with an aria label on phones). **Shop login** opens `/owner/login` with this shop's Shop ID filled in. If the owner of *this* shop is already logged in it changes to **Dashboard** and goes straight to `/admin/dashboard`.

## Dashboard

![The dashboard: udhaar outstanding, daily charts and orders per day](docs/screenshots/dashboard.png)

`/admin/dashboard` has the 7 / 14 / 30 day buttons at the top. They control every chart. Below the udhaar charts there is an **Orders from the shop** section:

- four stat cards: orders in the range, their total value, the average order and new orders waiting,
- a bar graph of orders per day (bars in the orders colour `#F2B705` with a darker `#C99400` outline; hover or use the arrow keys for the number of orders and the order value in rupees),
- a **Show as table** button, like the other charts.

Orders are counted on their **Indian date** (an order at 11:30 pm India time is that day's order, not the next day's, as it would be in UTC), and cancelled orders are left out. The udhaar given bars are `#D93025`, payments received `#0C831F` and the outstanding line is green.

## WhatsApp message formats

| Order message | Bill message |
| --- | --- |
| ![The order message the shop receives](docs/screenshots/whatsapp-order.png) | ![The bill message with the View full bill link](docs/screenshots/whatsapp-bill.png) |

WhatsApp shows `*text*` in bold and keeps line breaks. **Every message is built in one file, `app/messages.py`**, so the formats are the same everywhere and the website only opens the ready-made link.

**Customer bill** (the "Share on WhatsApp" button on the bill page; the labels are also written in Hindi and Marathi when the website is in those languages):

```text
*Sharma Kirana Store*
Bill No: HK-12-20261111
Customer: Rahul Tiwari
Period: 1 Nov 2026 to 11 Nov 2026

*Purchases*
11 Nov: Toor dal 2 kg, Basmati rice 1 kg = Rs. 365
12 Nov: Masala chips x3 = Rs. 30

*Payments*
12 Nov: Rs. 200

Previous balance: Rs. 0
Total purchases: Rs. 395
Total paid: Rs. 200
*Balance due: Rs. 195*

View full bill: https://your-site/bill/?t=...
Thank you for shopping with us.
```

A section with no rows is left out. With more than 15 days of purchases only the latest 10 days are listed, followed by "and X more days, see full bill" (payments are cut the same way), so the `wa.me` link never becomes too long. The totals always count every day.

**The public "View full bill" link.** `/bill/?t=TOKEN` is a public, read only page for ONE customer and ONE date range, with a **Download PDF / Print** button and no menu. The token is signed with `SESSION_SECRET` (`itsdangerous`, with its own salt), holds only the customer id and the dates, and stops working after 30 days. It cannot be guessed or edited (changing a letter makes it invalid), it cannot be used as a login cookie (and the cookie cannot be used as a bill token), and the server returns only that customer's bill, so the rest of the khata stays private. An invalid or expired link shows a friendly message. Changing `SESSION_SECRET` makes every sent bill link stop working. The link address comes from the shopkeeper's own browser address (the `Origin` header, or `X-Forwarded-Proto` and the host behind Render).

**Customer order** (the "Order on WhatsApp" message to the shop):

```text
*Sharma Kirana Store*
*Order #23*

1. Toor dal (1 kg) x 2 = Rs. 280
2. Basmati rice (1 kg) x 1 = Rs. 85
3. Masala chips (1 pack) x 3 = Rs. 30

*Total: Rs. 395*

Name: Rahul Tiwari
Phone: 9876543210
Address: 12, Shanti Nagar, Andheri East
Landmark: Near the temple
Note: Please deliver after 6 PM
```

**Payment reminder** (the polite sentence is written by the AI in the chosen language; the shop name and the balance are added by `messages.py`, so the amount is always exact):

```text
*Sharma Kirana Store*
Namaste Rahul ji, a gentle reminder that a payment is pending on your account. Thank you!

*Balance due: Rs. 1,240*
Last payment: 12 Oct 2026
```

## Customer bills

![A customer bill with the Print, WhatsApp and Copy link buttons](docs/screenshots/invoice.png)

Every customer in Khata has a **Generate Bill** button (also in the customer panel). It opens `/admin/bill/?customer=ID` (a query parameter, because the website is a static export and cannot use `[id]` routes). The public copy that customers open from WhatsApp is `/bill/?t=TOKEN` (see "WhatsApp message formats").

The bill has:

- a header with the shop name (plus `SHOP_ADDRESS` and `SHOP_PHONE` if set), the customer's name and phone, a bill number such as `HK-12-20261111` (customer id and the date the bill was made), the bill date and the period it covers
- a table with **one row per day**: the date, the items bought that day, and the total for the day (all credits of the same Indian date are combined)
- the payments in the period, with their dates
- a summary: **previous balance**, **total purchases**, **total paid** and a bold **balance due**

Period picker: **All time** (default), **Last 30 days**, **This month** or **Custom** dates. When the period does not start at the customer's first entry, the previous balance holds what was owed before the start date, so the balance due is always right:

```text
balance due = previous balance + total purchases - total paid
```

Everything is calculated from the transactions when the bill is opened. Nothing is stored. Days follow Indian time (IST).

- **Download PDF / Print** uses the browser's print dialog (choose "Save as PDF" to get a file). A print stylesheet hides the menus and buttons and removes colours and backgrounds, so the bill prints as plain black on white, on one A4 page for a normal bill.
- **Share on WhatsApp** opens a `wa.me` link to the customer's number with the structured bill message (see "WhatsApp message formats") and the public "View full bill" link. **Copy link** copies that public link. If the customer has no phone number, the page shows the "add phone number" form instead.

## WhatsApp: wa.me links and the Cloud API

Reminders are never sent without approval, and never to an invalid number.

- **Without Cloud API settings (default):** after approval the shopkeeper gets a `wa.me` link for each reminder. The website shows it as a big green **Open in WhatsApp** button. Tapping it opens WhatsApp with the message ready, and the shopkeeper presses send. The reminder stays `approved`, because the app cannot know if the message was really sent.
- **With the Cloud API:** set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` and `WHATSAPP_TEMPLATE_NAME`. The Cloud API cannot send free text to a customer who has not messaged recently, so reminders go out as an approved **template** with three body parameters, in this order: `{{1}}` customer name, `{{2}}` amount (for example `Rs. 1,240`), `{{3}}` shop name. Example template body:

  ```text
  Namaste {{1}} ji, {{3}} se yaad dila rahe hain ki aapka {{2}} baaki hai. Jab suvidha ho tab de dijiye. Dhanyavaad!
  ```

  Success sets the status to `sent`. If sending fails, the status is `failed` and the `wa.me` link is returned as a fallback.
- **No time limit:** approved reminders go out (or get their link) immediately, at any hour.

Reminder statuses: `drafted`, `approved`, `rejected`, `sent`, `failed`.

## Evals and tests

**Evals** run only `understand` and `extract_entries` on 34 realistic messages: typed notes (multiple entries, payments, missing amounts, spelling mistakes, questions, phone updates, reminders, unclear) and 9 voice-style notes (one total for many items, separate amounts, a mix of both, rambling speech with filler words, price list cases and Hindi script). They compare the result with what is expected, print accuracy per category and list every failure. They never write to the database.

```powershell
python -m evals.evaluate
```

The evals price items from the fixed starter catalogue, not from your products table, so editing prices never changes their result. The script pauses between messages because the free Gemini plan allows about 15 requests per minute, so a full run takes a few minutes. Last run: **34 of 34 correct (100%)**, including all 9 voice-style messages.

**Unit tests** cover the pure Python parts: price lookup, phone validation, `wa.me` links, the `check_entries` rules, the routing functions, the translation table (every sentence exists in all three languages), the numbers behind the charts, the bill (grouping by day, previous balance, totals and the endpoint), the speech providers (Sarvam first, Gemini as the fallback, and the `/api/voice` endpoint) and the "one total for many items" rule with a fake model. Languages and AI pictures are covered by `tests/test_languages_ai.py`: the free delivery rule, the language fallback (a missing translation shows English), search in English, Hinglish, Hindi and Marathi, the AI prompt and subjects, reading Gemini's answer, its error codes, the generation script (retries, free plan stop, text redraws) and the routes that carry the new fields. Photos, messages and bills are covered by `tests/test_photos_messages.py`: upload checks (type, 5 MB limit, damaged and fake pictures), the resize to WebP, the Pexels helper with a fake internet, the exact bill, order and reminder messages (including the 15 day cut off), the signed bill link (valid, edited, wrong secret, expired, never another customer) and orders per day on Indian dates. The shop is covered too (`tests/test_shop.py`): order totals come from database prices and not from the request, bad orders are rejected (unavailable or unknown products, quantities above 50, invalid phones, too many orders), the exact WhatsApp message and link encoding, "Add to khata as udhaar" (right credit, never twice, retry after a failure), every private route answering 401 without a login, the login cookie and rate limit, Hinglish product search, and the AI price lookup. The database is replaced by a fake (and blocked by default), so they need no internet, no database and no API key. `tests/test_multishop.py` covers the platform: the Shop ID rules, sign up (every box, a taken ID, hashes only), login (same answer for a wrong password and an unknown shop, the per Shop ID and per address limits), logout, forged cookies, the shop that private routes use (always the one in the cookie, even when a request names another), recovery codes (once only, loose typing, wrong shop, rate limit, new codes), settings, public routes by Shop ID, orders that refuse another shop's products, bill links, the conversation names and the migration's setting checks.

```powershell
python -m pytest
```

**Real database tests.** `tests/integration/test_multishop_db.py` runs the real SQL in a temporary schema of your Neon database (created and dropped by the test, your real tables are never touched). It checks that every function keeps shops apart, that stock goes down once and comes back, that a negative stock is refused, that deleting one shop leaves the other, and that the migration moves every row of an old one-shop schema, can run twice, and changes nothing when it fails. It is switched off unless you ask for it:

```powershell
$env:HK_INTEGRATION = "1"
python -m pytest tests/integration -q
```

Last run: 439 unit tests passed, and the 27 real database tests passed.

## Deploy on Render (one service)

The app is live at **<https://hisaabkitaab-vmcz.onrender.com>** (Render free plan, one Docker web service).

The `Dockerfile` builds the Next.js static export (the `frontend/public/images` folder goes into it), installs the Python packages and starts `uvicorn` on the `PORT` that Render provides, with `--proxy-headers` so the app sees the real visitor address and https behind Render's proxy. `render.yaml` describes a single web service in the Ohio region with a health check at `/api/health`. The same image was built and started with Docker on a Windows computer before this was written.

**Before you deploy: checklist**

- The code is on GitHub (`.env`, `venv`, `node_modules` and `frontend/out` are ignored, so no secret is pushed).
- You have a Neon database and its connection string.
- You have a Gemini API key (the chat, voice and translations use it).

**Steps**

1. In Render choose **New**, then **Blueprint**, and select the repository. Render reads `render.yaml`.
2. Render asks for the values marked `sync: false`. Fill in:

| Variable | Required | What to put |
| --- | --- | --- |
| `GEMINI_API_KEY` | yes | Your Gemini key |
| `DATABASE_URL` | yes | The Neon connection string. **Use the plain string from Neon's Connect button, without the `hostaddr=` part** that you added on your own computer to get around a DNS block: that part pins one IP address, and Render does not need it |
| `SESSION_SECRET` | automatic | Render generates it (`generateValue: true`). Changing it logs everyone out and breaks sent bill links |
| `CHAT_MODEL` | no | Leave empty for the default |
| `IMAGE_MODEL` | no | Already filled (`gemini-nano-banana-2.1`) |
| `PEXELS_API_KEY`, `SARVAM_API_KEY`, `WHATSAPP_*`, `LANGFUSE_*` | no | Only if you use them |

3. Deploy. The first build takes a few minutes. When the health check passes, open the Render URL: the shop is at `/` and the shopkeeper login at `/admin`.
4. Open the Render URL, open **Sign up as shopkeeper** (or log in as `sharma-kirana` if you moved from the one shop version), and check Products, Orders and the Dashboard. Shop names, WhatsApp numbers and passwords are not environment variables any more: each owner sets them in the app.

**What happens on the first start.** The app creates the tables it needs (it only adds, it never deletes) and opens its connections to Neon. On a database from the one shop version it stops and tells you to run `python -m app.migrate_multishop` first (run it on your own computer, once). The shop data lives in the database, not on the server.

**What is stored where (so a restart loses nothing).**
- Customers, orders, products, prices, translations and the pictures uploaded or made on the Products page: in the Neon database.
- The 13 category pictures: files in `frontend/public/images/categories` (committed to the repository, so they are rebuilt into every deploy).
- The Render disk is wiped on every restart, and nothing important is kept on it.

**Free plan notes.** A free Render service goes to sleep after about 15 minutes without visits, and the first visit afterwards takes up to a minute to wake it. Neon's free database also pauses when idle, so the first request after a quiet period can be slow. Both are normal. The in-memory rate limits restart when the service restarts.

**Running the one-off scripts.** Render's free plan has no shell. Run `python -m app.translate_catalogue` and `python -m app.generate_images` (or `python -m app.fetch_images`) on your own computer: they use the same Neon database as the deployed site, so the result appears on the live shop at once.

**Updating.** Push to the `main` branch on GitHub and Render builds and deploys again by itself.

You can test the same image locally if you have Docker:

```powershell
docker build -t hisaabkitaab .
docker run --rm -p 8000:8000 --env-file .env hisaabkitaab
```

## Known limitations

- **One login per shop.** A shop has one owner password and no staff roles; everyone with it has full access. A forgotten password is reset with a recovery code. If the owner has lost both, the platform operator has to reset the password hash in the database.
- **No e-mail or SMS.** Sign up and password recovery use no e-mail, so the 8 recovery codes are the only way back; keep them safe.
- **Shop IDs cannot be changed or deleted from the website.** A link and a QR code depend on the Shop ID. Deleting a shop is a script action (`database.delete_shop`).
- **Orders are not payments.** The shop does not take money. An order is a WhatsApp message to the shop, and delivery and payment are arranged there.
- **The order reaches the shop only when the customer presses send in WhatsApp.** The order is also saved in the Orders page right away, so a customer who never presses send still shows up there as a new order.
- **AI pictures need a paid Gemini plan.** The free plan allows no image requests, so until billing is turned on the shop shows letter tiles. The way Gemini's image answer is read was written from the documentation and has not been tried against a real successful answer.
- **Hindi and Marathi names are machine written.** Please read them once and fix any that sound wrong on `/admin/products`.
- **A translated name is not used by the AI chat.** Notes are still read in English or Hinglish names; Hindi and Marathi names are for the shop page.
- **Stock is optional and simple.** It goes down when the owner confirms an order, not when the customer orders, so two customers can both order the last item; the second order is then confirmed with the stock clamped at 0.
- **Rate limits live in memory.** The login and per-address order limits reset when the server restarts (the per-phone order limit is counted in the database).
- **Shops share one database and one set of platform keys.** All shops use the same Gemini, Sarvam and Pexels keys, and the same rate limits are in memory per server.
- **Gemini free plan limits.** About 15 requests per minute. When it is reached the API answers with a friendly "AI is busy, try again" message.
- **Prices are only as good as your products page.** The AI reads the prices you set. For an item that is not in the shop it falls back to the built-in list of 25 items with rough prices. The reply always says when an amount came from a price list. Unknown items or units always lead to a question.
- **Names depend on the AI.** The model may shorten a name (for example "ZZ Test Ravi" became "Ravi"). A name must match an existing customer, ignoring capitals and words like "ji".
- **Whole rupees only.** Amounts are stored as integers.
- **Reminders are not de-duplicated.** Asking for reminders twice drafts them twice.
- **Cloud API is untested here.** Sending through the WhatsApp Cloud API needs your own Meta business account and approved template. The code path follows the Cloud API documentation, but it was only tested with `wa.me` links.
- **Chat history is kept per browser.** The conversation id lives in the browser, so another device starts a new conversation (the ledger itself is shared).
- **Translations were written by an AI.** The Hindi and Marathi texts read naturally but have not been reviewed by a native speaker. Customer names and item names stay in English letters, so a Hindi reply can mix scripts (for example "Meena के honey 1 kg की रकम कितनी है?"). Reminder messages to customers are written in the language selected at the time.
- **Addresses are edited on the website only.** There is no chat command for them yet.
- **Chart colours.** Udhaar is red and payments are green everywhere, to match the rest of the app. That pair is a little hard to tell apart for some colour blind readers (checked with a validator: allowed only with extra cues), so every chart also has a legend, exact values on hover or keyboard, and a "Show as table" view.
- **Sarvam was not tested with a real key.** The Sarvam request follows its official documentation and is covered by tests with a fake server, but it has only run against the fake. Without a key, every voice note goes through Gemini, which was tested with real audio.
- **Spoken notes depend on the transcript.** If the speech provider mishears a number (for example drops "1500"), the amount is taken from the price list when the items are known, and the reply says so. Check the transcript shown in the chat.
- **Database calls can still be slow on some networks.** `database.py` now keeps a small pool of connections to Neon, so only the first call after a quiet period pays for opening one. On a network where each round trip to Neon takes a second (measured here: 2.4 seconds per call before the pool, 0.9 seconds after), a page that needs several calls, such as "Add to khata" (about 7 calls), still takes a few seconds.
