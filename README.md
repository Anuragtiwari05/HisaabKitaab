# HisaabKitaab

An AI assistant for small kirana shops in India. The shopkeeper types messy Hinglish notes about udhaar (credit), and the app keeps the ledger, answers questions and sends polite payment reminders, but only after the shopkeeper approves each one.

> Built as a LangChain + LangGraph learning project: structured output, an agent with tools, human in the loop approval, and persistent state in PostgreSQL.

The app has **two sides**:

| Side | Address | Who | What |
| --- | --- | --- | --- |
| **Customer shop** | `/` | Anyone, no login | Browse items by category, search (Hinglish works), fill a cart, check out and send the order to the shop on WhatsApp. |
| **Shopkeeper panel** | `/admin` | The shopkeeper, with a password | The AI chat, Khata, Dashboard, Reminders, bills, plus Products (prices and stock) and Orders. |

## The problem

Many kirana shops still keep udhaar in a paper notebook. Entries are messy ("Sharma ji 2 kg dal aur 1 litre tel, baaki baad mein"), balances are added up by hand, and asking customers for money is awkward, so overdue amounts are forgotten. HisaabKitaab lets the shopkeeper write the way they speak:

1. **Ledger from messy notes.** "Sharma ji ko 2 kg dal udhaar, Gupta ne 500 diye" becomes clean credit and payment entries.
2. **Questions in plain language.** "Sharma ji ka kitna baaki hai?" or "Sabse zyada kiska baaki hai?"
3. **Polite reminders with approval.** The app finds customers who have not paid for a while, drafts a respectful WhatsApp message for each, waits for the shopkeeper to approve or reject every one, and only then sends.

The app never guesses money. If an amount is missing and cannot be found in the price list, it asks a question first.

## Features

- **Online shop for customers.** Items grouped by category with a sticky category menu (a sidebar on wide screens, a row of chips on phones) that highlights the category you are looking at, a search box that understands Hinglish ("chawal" finds rice, "daal" finds dal), a cart that survives a page refresh, and a checkout that ends in a ready WhatsApp message to the shop. See "Online shop" below.
- **Products and prices page.** The shopkeeper edits names, units and prices in place, marks items out of stock with one tap, and adds, deletes, renames and reorders products and categories. The AI uses the same prices. See "Managing products and prices".
- **Orders page.** Incoming orders with status filters, the items and address of each order, a WhatsApp link to the customer, and an "Add to khata as udhaar" button. A red badge in the menu shows how many orders are new.
- **Shopkeeper login.** One password protects every private page and API route. See "Login and security".
- **Voice notes.** Tap the microphone in the chat, say the note in Hinglish (for example "Sharma ji ne 2 kilo dal aur 15 kilo chawal liye hain, jiska total bill 1500 rupaye bana hai"), tap again to stop. It is handled exactly like a typed message. See "Voice input" below.
- **Bills for every customer.** A "Generate Bill" button on every customer in Khata opens a professional invoice with one row per day, payments, the balance before the period, and the balance due. Print it (or save it as PDF) or share a short summary on WhatsApp. See "Customer bills" below.
- **Three languages.** A drop down at the very top of every page switches the whole website, and the assistant's replies, between English, Hindi and Marathi. The choice is remembered in the browser. You can still write your notes in English, Hindi, Marathi or Hinglish.
- **Dashboard charts.** A bar chart of udhaar given next to payments received for each day, and a line chart of how the total outstanding grows, with a 7, 14 or 30 day filter. Hover (or use the arrow keys) for exact numbers, or switch any chart to a table.
- **Customer overview.** Click a customer in Khata to see totals (udhaar given, paid, balance, number of entries), a day by day chart of their udhaar and payments, every entry with the balance after it, and their contact details (phone and address, both editable).
- **Structured, plain design.** A ledger style layout: dark side bar, thin bordered panels, real tables, no decoration. On phones the side bar becomes a tab bar and tables become lists.

## How it works

### The two sides

```mermaid
flowchart LR
    subgraph PUBLIC["Customer side (no login)"]
        SHOP["Shop page /<br/>categories, search, cart"] --> CHECKOUT["Checkout form"]
        CHECKOUT -- "POST /api/orders<br/>(product ids and quantities only)" --> PRICE
    end

    PRICE["Server prices the cart<br/>from the products table"] --> ORDERS[("orders and<br/>order_items")]
    PRICE --> LINK["WhatsApp message<br/>and wa.me link"] --> WA([Customer sends it<br/>to the shop on WhatsApp])

    subgraph PRIVATE["Shopkeeper side (/admin, password and signed cookie)"]
        LOGIN["/admin/login"] --> PANEL["Chat, Khata, Dashboard,<br/>Reminders, Bills"]
        LOGIN --> PRODUCTS["Products page<br/>prices and stock"]
        LOGIN --> ORDERPAGE["Orders page"]
    end

    PRODUCTS --> PRODUCTSTABLE[("categories and<br/>products")]
    PRODUCTSTABLE --> PRICE
    PRODUCTSTABLE -- "same prices" --> AI["AI chat: amounts from<br/>items with no amount"]
    PANEL --> AI
    ORDERS --> ORDERPAGE
    ORDERPAGE -- "Add to khata as udhaar<br/>(once per order)" --> KHATA[("customers and<br/>transactions")]
    PANEL --> KHATA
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
- **Frontend:** Next.js (static export), TypeScript, Tailwind CSS, hand drawn SVG charts (no chart library)
- **Tracing (optional):** Langfuse
- **WhatsApp:** `wa.me` links, or the WhatsApp Cloud API with an approved template
- **Tests:** pytest

## Project layout

```text
app/
  config.py       settings from .env (fails fast if a key is missing)
  database.py     tables and SQL functions (balances are always calculated)
  schemas.py      Pydantic models the AI fills in
  state.py        the graph state
  prices.py       prices for the AI: shop products first, built-in list second; Hinglish matching and search
  auth.py         shopkeeper login: password check, signed cookie, rate limiter
  orders.py       order rules: check the form, price the cart, WhatsApp message, add to khata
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
  app/page.tsx                     the customer shop (/)
  app/admin/login/                 the login page
  app/admin/(panel)/               every private page: chat, khata, dashboard, reminders, bill, products, orders
  components/shop/                 the customer shop (categories, products, cart, checkout)
  lib/cart.ts                      the cart, saved in the browser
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

Put these in `.env` (never commit this file). On Render they are set in the dashboard. The app refuses to start when `GEMINI_API_KEY`, `DATABASE_URL`, `ADMIN_PASSWORD`, `SESSION_SECRET` or `SHOP_WHATSAPP_NUMBER` is missing, and says which one.

| Variable | Required | Meaning |
| --- | --- | --- |
| `GEMINI_API_KEY` | yes | Google Gemini API key |
| `DATABASE_URL` | yes | Neon connection string (`postgresql://...?sslmode=require`) |
| `ADMIN_PASSWORD` | yes | The one password for the `/admin` pages |
| `SESSION_SECRET` | yes | At least 16 random characters that sign the login cookie. Create one with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `SHOP_WHATSAPP_NUMBER` | yes | The shop's WhatsApp number that receives orders: `91` and 10 digits, for example `919876543210` |
| `CHAT_MODEL` | no | Gemini model name (default `gemini-3.5-flash-lite`) |
| `SHOP_NAME` | no | Shown on the shop page and used in reminder messages (default `Sharma Kirana Store`) |
| `OVERDUE_DAYS` | no | Days without payment before a customer is overdue (default `30`) |
| `SHOP_ADDRESS`, `SHOP_PHONE` | no | Printed at the top of every bill. Left out when empty |
| `SARVAM_API_KEY` | no | Sarvam AI key for voice notes. Without it, Gemini transcribes the audio instead |
| `WHATSAPP_TOKEN` | no | WhatsApp Cloud API access token |
| `WHATSAPP_PHONE_NUMBER_ID` | no | Cloud API phone number id |
| `WHATSAPP_TEMPLATE_NAME` | no | Name of your approved reminder template |
| `WHATSAPP_TEMPLATE_LANG` | no | Template language code, for example `en` or `hi` (default `en`) |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | no | Turns on Langfuse tracing when both keys are set |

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

`python main.py --thread abc` uses another conversation id, and `python main.py --lang hi` answers in Hindi (`en` English, `mr` Marathi). The default conversation is called `terminal`, so it continues after a restart.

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

Open <http://localhost:3000> for the customer shop and <http://localhost:3000/admin> for the shopkeeper panel. In development the frontend calls `http://localhost:8000` (change it with `NEXT_PUBLIC_API_URL`, for example in `frontend/.env.local`). The backend allows CORS, including the login cookie, for ports 3000.

**One service, like production:** build the website once and let FastAPI serve it.

```powershell
cd frontend
npm run build
cd ..
uvicorn app.api:app --port 8000
```

Open <http://localhost:8000> for the shop and <http://localhost:8000/admin> for the shopkeeper panel. The backend serves `frontend/out` at `/` after all `/api` routes.

## API

**Public** (no login):

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Health check |
| `GET /api/shop/catalogue` | The shop name and every category that has products, each with `id`, `name`, `unit`, `price`, `is_available` and Hinglish search `keywords` |
| `POST /api/orders` | Body `{items: [{product_id, quantity, expected_price?}], name, phone, address, landmark?, note?}`. Prices and the total are worked out by the server. Returns `{order_id, total, items, whatsapp_url}`. Errors: `422` with `field` (a wrong form field, or a quantity outside 1 to 50), `409` with `changes` (an item is out of stock, removed, or its price differs from `expected_price`; nothing is saved), `429` (too many orders) |
| `POST /api/admin/login` | Body `{password}`. Sets the login cookie. `401` for a wrong password, `429` after 10 tries in 15 minutes from one address |
| `POST /api/admin/logout` | Removes the login cookie |
| `GET /api/admin/status` | `{logged_in: true or false}`, used by the login page |

**Private** (every one answers `401` without a valid login cookie):

| Method and path | Purpose |
| --- | --- |
| `GET /api/admin/session` | `200` when logged in, `401` otherwise |
| `POST /api/chat` | Body `{message, thread_id, language}` (`language` is `en`, `hi` or `mr`, default `en`). Returns `{reply, approval, sent_results}`. `approval` holds the drafts when the graph paused for approval, otherwise `null`. |
| `POST /api/reminders/decision` | Body `{thread_id, decisions: [{reminder_id, approved}], language}`. Resumes the paused graph. Anything not approved counts as rejected. Returns 409 if nothing is waiting. |
| `POST /api/voice` | Multipart form: `audio` (a recording, up to about 5 MB), `thread_id`, `language`. Answers with two JSON lines as the work finishes: the transcript, then the reply from the same graph as `/api/chat` |
| `GET /api/customers` | All customers with balance, phone, address and last payment, biggest balance first |
| `GET /api/customers/{name}` | One customer's overview: `summary`, `totals`, `daily` (udhaar and payments per day) and `history` (every entry with `balance_after`) |
| `GET /api/customers/{id}/bill` | `?start=YYYY-MM-DD&end=YYYY-MM-DD` (both optional, no dates means the full history). Shop and customer details, bill number, the balance before the range, one purchase row per day, the payments and the totals |
| `GET /api/stats/daily` | `?days=14` (7 to 90). Udhaar given, payments received and total outstanding for each day, for the dashboard charts |
| `GET /api/dues/top` | Customers who owe the most (`?limit=5`) |
| `GET /api/overdue` | Overdue customers with `days_overdue` |
| `GET /api/reminders` | Reminder history with status |
| `PUT /api/customers/{id}/phone` | Body `{phone}`. Validates and stores `91XXXXXXXXXX` |
| `PUT /api/customers/{id}/address` | Body `{address}` (up to 300 characters, empty clears it) |
| `GET /api/admin/catalogue` | Every category (even empty ones) with all its products, available or not |
| `POST /api/admin/categories`, `PATCH` and `DELETE /api/admin/categories/{id}`, `POST .../{id}/move` | Add, rename or change the emoji, delete (`409` while it still has products), move up or down |
| `POST /api/admin/products`, `PATCH` and `DELETE /api/admin/products/{id}`, `POST .../{id}/move` | Add, change name, price, unit, stock or category, delete, move up or down inside the category |
| `GET /api/admin/orders` | `?status=new` (or `confirmed`, `delivered`, `cancelled`). Newest first, with `item_count` |
| `GET /api/admin/orders/{id}` | One order with its items |
| `PATCH /api/admin/orders/{id}/status` | Body `{status}` |
| `POST /api/admin/orders/{id}/khata` | Adds the order to the khata as one udhaar entry. `409` when it is already there or the order is cancelled |
| `GET /api/admin/orders-summary` | How many orders are in each status (the red badge) |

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

## Online shop

The shop page (`/`) works like this:

1. **Browse.** Items are grouped by category. On wide screens a sticky sidebar lists every category with its emoji and item count. On phones a row of chips stays stuck to the top. Tapping a category scrolls smoothly to it, and the category you are looking at is highlighted while you scroll. Items have no photos: each card shows the category emoji on a coloured tile.
2. **Search.** Every word typed must be found in the item name, its category or its Hinglish keywords. "chawal" finds the rice items and "daal" finds the dal items. The keywords come from the same word lists as the AI price lookup (`app/prices.py`), so they stay in step.
3. **Cart.** "Add" turns into minus, quantity and plus. The most you can order of one item is 50. On phones a bar at the bottom shows "6 items, Rs. 395, View cart" and opens the cart. On wide screens the cart is a panel on the right. The cart is saved in the browser (`localStorage`), but only product ids and quantities: prices are always read fresh from the shop. Items that are out of stock cannot be added, and an item that becomes unavailable is removed from a saved cart with a message.
4. **Checkout.** Name, phone (10 digits starting with 6 to 9) and full address are required. Landmark and note are optional. The form is checked in the browser and again on the server.
5. **Order on WhatsApp.** The browser sends only product ids, quantities and the form. The server then:
   - checks that every product exists and is available,
   - uses the **current database prices** and works out every line and the total (it never trusts the browser's prices),
   - saves the order and its items (with the name and price copied at that moment, so a later price change never changes an old order),
   - builds the message and a `wa.me` link to `SHOP_WHATSAPP_NUMBER`.
   If an item became unavailable or a price changed since the customer added it, nothing is saved. The customer sees what changed, the cart is updated, and they press the button again.
6. **Thank you.** The browser opens the WhatsApp link, empties the cart and shows the order number with an "Open WhatsApp again" button (browsers sometimes block the window that opens by itself). The order reaches the shop when the customer presses send in WhatsApp.

The message looks like this:

```text
New order #23 from HisaabKitaab
Name: Rahul Tiwari
Phone: 9876543210

1. Toor dal (1 kg) x 2 = Rs. 280
2. Basmati rice (1 kg) x 1 = Rs. 85
3. Masala chips (1 pack) x 3 = Rs. 30

Total: Rs. 395

Address: 12, Shanti Nagar, Andheri East
Landmark: Near the temple
Note: Please deliver after 6 PM
```

Limits against abuse: 5 orders per phone number per hour (counted in the database) and 20 orders per hour from one internet address.

## Managing products and prices

The **Products** page (`/admin/products`) is where prices are set.

- Change a name, unit or price in its row. It is saved when you leave the box or press Enter. A price must be a whole number of rupees, 1 or more.
- The switch next to each item marks it **In stock** or **Out of stock**. Out of stock items stay on the shop page, greyed out, and cannot be ordered.
- Add products at the bottom of each category. Delete a product with the bin button (it asks first). Old orders keep their own copy of the name and price.
- Add, rename (and change the emoji of), reorder and delete categories. A category can only be deleted when it has no products.
- The search box here understands Hinglish too.

The **AI uses the same prices.** When a note has items but no amount ("Sharma ji ko 2 kg dal udhaar"), `app/prices.py` looks in the products table first, matching Hinglish names and spelling mistakes ("daal", "chawal", "sabbun"). Only when no product matches does it use the small built-in price list. The reply still says when an amount came from a price list. Details:

- When a note says only "dal" or "rice", the **first matching product** (in the order on the Products page) is used. Use the arrows to choose which one is first.
- A pack size is understood: "500 g dal" costs half of "Toor dal, 1 kg", and "2 dozen ande" costs 24 pieces of "Eggs, 6 pieces". When a note matches a pack (for example "1 kg ghee" and a "Ghee, 1 kg" product exists), that pack is used.
- If a product matches but the unit does not fit (kg of eggs), the amount stays unknown and the app asks. It never falls back to a guess.
- The first time the app starts, a starter catalogue of 60 items in 13 categories is added, but only when the products table is empty. Names are generic (no brands, no pictures). If you later delete every product and restart, the starter catalogue is added again.

## Orders and the khata

The **Orders** page (`/admin/orders`) lists orders newest first with filters (all, new, confirmed, delivered, cancelled) and the number in each. It refreshes by itself every 30 seconds. Tap an order to:

- see the items (with the price at order time), the address, the landmark and the note,
- change its status,
- open the customer's WhatsApp chat,
- **Add to khata as udhaar.** This finds the customer by name (ignoring capitals), or creates them with the order's phone and address. Then it saves ONE credit entry for the order total, with all items listed and the order number. Saved details of an existing customer are never overwritten, only filled in when empty. The database marks the order in the same step that checks it, so it can never be added twice, even with two quick taps. A cancelled order cannot be added.

The same count of new orders shows as a badge in the menu and as a box on the Dashboard.

## Login and security

- Every `/admin` page and every private API route needs the shopkeeper login. Open an admin page while logged out and you are sent to `/admin/login`. The pages themselves are plain files with no data in them; all data comes from the API, which answers `401` without the cookie. The shop page, the catalogue, `POST /api/orders` and `/api/health` stay open.
- You log in with the single `ADMIN_PASSWORD`. It is compared with `secrets.compare_digest`, so timing reveals nothing. After 10 tries in 15 minutes from one address the login answers `429`.
- A correct password sets a cookie that is **signed** with `SESSION_SECRET`, **HTTP-only** (page scripts cannot read it), `SameSite=Lax`, **Secure** on every real domain (only plain `localhost` is exempt) and valid for 7 days. Changing `SESSION_SECRET` logs everyone out. The **Log out** button removes the cookie.
- The in-memory rate limits restart with the server.

## Database tables

The three udhaar tables (`customers`, `transactions`, `reminders`) are unchanged. Four tables were added for the shop, and `init_db()` creates them if they are missing:

| Table | Columns |
| --- | --- |
| `categories` | `id`, `name` (unique, ignoring capitals), `emoji`, `sort_order`, `created_at` |
| `products` | `id`, `category_id`, `name`, `price` (whole rupees, must be above 0), `unit` (for example `1 kg`), `is_available`, `sort_order`, `created_at` |
| `orders` | `id`, `customer_name`, `customer_phone`, `address`, `landmark`, `note`, `total`, `status` (`new`, `confirmed`, `delivered` or `cancelled`), `created_at`, plus `khata_added_at` and `khata_transaction_id` (set when the order is added to the khata) |
| `order_items` | `id`, `order_id`, `product_id`, `product_name`, `unit`, `price`, `quantity`, `line_total` (name and price are copied at order time) |

## Customer bills

Every customer in Khata has a **Generate Bill** button (also in the customer panel). It opens `/bill/?customer=ID` (a query parameter, because the website is a static export and cannot use `[id]` routes).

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
- **Share on WhatsApp** opens a `wa.me` link to the customer's number with a short, polite text: total purchases, total paid, balance due and the shop name. If the customer has no phone number, the page shows the "add phone number" form instead.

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

**Unit tests** cover the pure Python parts: price lookup, phone validation, `wa.me` links, the `check_entries` rules, the routing functions, the translation table (every sentence exists in all three languages), the numbers behind the charts, the bill (grouping by day, previous balance, totals and the endpoint), the speech providers (Sarvam first, Gemini as the fallback, and the `/api/voice` endpoint) and the "one total for many items" rule with a fake model. The shop is covered too (`tests/test_shop.py`): order totals come from database prices and not from the request, bad orders are rejected (unavailable or unknown products, quantities above 50, invalid phones, too many orders), the exact WhatsApp message and link encoding, "Add to khata as udhaar" (right credit, never twice, retry after a failure), every private route answering 401 without a login, the login cookie and rate limit, Hinglish product search, and the AI price lookup. The database is replaced by a fake (and blocked by default), so they need no internet, no database and no API key.

```powershell
python -m pytest
```

Last run: 177 passed.

## Deploy on Render (one service)

The `Dockerfile` builds the Next.js static export, installs the Python packages and starts `uvicorn` on the `PORT` that Render provides. `render.yaml` describes a single web service in the Ohio region with a health check at `/api/health`.

1. Push the repository to GitHub (`.env`, `venv`, `node_modules` and `.next` are ignored).
2. In Render choose **New**, then **Blueprint**, and select the repository.
3. Render lists every environment variable from `render.yaml`. Fill in at least `GEMINI_API_KEY`, `DATABASE_URL`, `ADMIN_PASSWORD`, `SESSION_SECRET` and `SHOP_WHATSAPP_NUMBER` (the app does not start without them). The others can stay empty to use the defaults or to skip WhatsApp and Langfuse.
4. Deploy. When the health check passes, open the Render URL.

You can test the same image locally if you have Docker:

```powershell
docker build -t hisaabkitaab .
docker run --rm -p 8000:8000 --env-file .env hisaabkitaab
```

## Known limitations

- **One shopkeeper password.** There are no user accounts, roles or password reset. Everyone with the password has full access. To change it, change `ADMIN_PASSWORD` and restart.
- **Orders are not payments.** The shop does not take money. An order is a WhatsApp message to the shop, and delivery and payment are arranged there.
- **The order reaches the shop only when the customer presses send in WhatsApp.** The order is also saved in the Orders page right away, so a customer who never presses send still shows up there as a new order.
- **The shop page is in English only.** The shopkeeper pages have English, Hindi and Marathi.
- **No stock counts.** An item is either available or out of stock.
- **Rate limits live in memory.** The login and per-address order limits reset when the server restarts (the per-phone order limit is counted in the database).
- **One shop, one ledger.** There are no user accounts or multiple shops.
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
