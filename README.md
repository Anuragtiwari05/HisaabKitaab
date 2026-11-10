# HisaabKitaab

An AI assistant for small kirana shops in India. The shopkeeper types messy Hinglish notes about udhaar (credit), and the app keeps the ledger, answers questions and sends polite payment reminders, but only after the shopkeeper approves each one.

> Built as a LangChain + LangGraph learning project: structured output, an agent with tools, human in the loop approval, and persistent state in PostgreSQL.

## The problem

Many kirana shops still keep udhaar in a paper notebook. Entries are messy ("Sharma ji 2 kg dal aur 1 litre tel, baaki baad mein"), balances are added up by hand, and asking customers for money is awkward, so overdue amounts are forgotten. HisaabKitaab lets the shopkeeper write the way they speak:

1. **Ledger from messy notes.** "Sharma ji ko 2 kg dal udhaar, Gupta ne 500 diye" becomes clean credit and payment entries.
2. **Questions in plain language.** "Sharma ji ka kitna baaki hai?" or "Sabse zyada kiska baaki hai?"
3. **Polite reminders with approval.** The app finds customers who have not paid for a while, drafts a respectful WhatsApp message for each, waits for the shopkeeper to approve or reject every one, and only then sends.

The app never guesses money. If an amount is missing and cannot be found in the price list, it asks a question first.

## How it works

The whole app is one LangGraph graph. Steps that need language skills use Gemini; everything that touches money is plain Python.

```mermaid
flowchart TD
    START([Message]) --> understand
    understand{{"understand<br/>(intent)"}}

    understand -- add_entry --> extract_entries
    extract_entries --> check_entries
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
| `extract_entries` | AI (structured output) | Turns Hinglish into entries: customer, credit or payment, items, quantity, amount, phone. Missing amounts are looked up in the price list. |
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
- **Database:** Neon PostgreSQL with `psycopg` 3 (ledger tables and LangGraph checkpoints)
- **Frontend:** Next.js (static export), TypeScript, Tailwind CSS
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
  prices.py       price list and Hinglish item lookup
  tools.py        ledger tools for the agent
  nodes.py        every graph step
  graph.py        nodes, edges and routing functions
  service.py      chat() and resume(), PostgreSQL checkpointer
  whatsapp.py     phone validation, wa.me links, Cloud API sending
  tracing.py      optional Langfuse
  api.py          FastAPI endpoints (and serves frontend/out)
main.py           terminal chat
evals/            25 Hinglish test messages and the scorer
tests/            pytest tests for the pure Python parts
frontend/         Next.js website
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

Put these in `.env` (never commit this file). On Render they are set in the dashboard.

| Variable | Required | Meaning |
| --- | --- | --- |
| `GEMINI_API_KEY` | yes | Google Gemini API key |
| `DATABASE_URL` | yes | Neon connection string (`postgresql://...?sslmode=require`) |
| `CHAT_MODEL` | no | Gemini model name (default `gemini-3.5-flash-lite`) |
| `SHOP_NAME` | no | Used in reminder messages (default `Sharma Kirana Store`) |
| `OVERDUE_DAYS` | no | Days without payment before a customer is overdue (default `30`) |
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

`python main.py --thread abc` uses another conversation id. The default conversation is called `terminal`, so it continues after a restart.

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

Open <http://localhost:3000>. In development the frontend calls `http://localhost:8000` (change it with `NEXT_PUBLIC_API_URL`, for example in `frontend/.env.local`). The backend already allows CORS for ports 3000.

**One service, like production:** build the website once and let FastAPI serve it.

```powershell
cd frontend
npm run build
cd ..
uvicorn app.api:app --port 8000
```

Open <http://localhost:8000>. The backend serves `frontend/out` at `/` after all `/api` routes.

## API

| Method and path | Purpose |
| --- | --- |
| `POST /api/chat` | Body `{message, thread_id}`. Returns `{reply, approval, sent_results}`. `approval` holds the drafts when the graph paused for approval, otherwise `null`. |
| `POST /api/reminders/decision` | Body `{thread_id, decisions: [{reminder_id, approved}]}`. Resumes the paused graph. Anything not approved counts as rejected. Returns 409 if nothing is waiting. |
| `GET /api/customers` | All customers with balance, phone and last payment, biggest balance first |
| `GET /api/customers/{name}` | Summary and history of one customer |
| `GET /api/dues/top` | Customers who owe the most (`?limit=5`) |
| `GET /api/overdue` | Overdue customers with `days_overdue` |
| `GET /api/reminders` | Reminder history with status |
| `PUT /api/customers/{id}/phone` | Body `{phone}`. Validates and stores `91XXXXXXXXXX` |
| `GET /api/health` | Health check |

Interactive docs are at `/docs` while the server runs.

## WhatsApp: wa.me links and the Cloud API

Reminders are never sent without approval, and never to an invalid number.

- **Without Cloud API settings (default):** after approval the shopkeeper gets a `wa.me` link for each reminder. The website shows it as a big green **Open in WhatsApp** button. Tapping it opens WhatsApp with the message ready, and the shopkeeper presses send. The reminder stays `approved`, because the app cannot know if the message was really sent.
- **With the Cloud API:** set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` and `WHATSAPP_TEMPLATE_NAME`. The Cloud API cannot send free text to a customer who has not messaged recently, so reminders go out as an approved **template** with three body parameters, in this order: `{{1}}` customer name, `{{2}}` amount (for example `Rs. 1,240`), `{{3}}` shop name. Example template body:

  ```text
  Namaste {{1}} ji, {{3}} se yaad dila rahe hain ki aapka {{2}} baaki hai. Jab suvidha ho tab de dijiye. Dhanyavaad!
  ```

  Success sets the status to `sent`. If sending fails, the status is `failed` and the `wa.me` link is returned as a fallback.
- **Sending hours:** reminders go out only between 9 AM and 8 PM Indian time. Outside those hours nothing is sent and no link is offered. The reminders stay `approved` and the reply says so. Ask for reminders again during the day.

Reminder statuses: `drafted`, `approved`, `rejected`, `sent`, `failed`.

## Evals and tests

**Evals** run only `understand` and `extract_entries` on 25 realistic Hinglish messages (multiple entries, payments, missing amounts, spelling mistakes, questions, phone updates, reminders, unclear). They compare the result with what is expected, print accuracy per category and list every failure. They never write to the database.

```powershell
python -m evals.evaluate
```

The script pauses between messages because the free Gemini plan allows about 15 requests per minute, so a full run takes a few minutes. Last run: **25 of 25 correct (100%)**.

**Unit tests** cover the pure Python parts: price lookup, phone validation, `wa.me` links, the sending window, the `check_entries` rules and the routing functions. They need no internet, no database and no API key.

```powershell
python -m pytest
```

Last run: 75 passed.

## Deploy on Render (one service)

The `Dockerfile` builds the Next.js static export, installs the Python packages and starts `uvicorn` on the `PORT` that Render provides. `render.yaml` describes a single web service in the Ohio region with a health check at `/api/health`.

1. Push the repository to GitHub (`.env`, `venv`, `node_modules` and `.next` are ignored).
2. In Render choose **New**, then **Blueprint**, and select the repository.
3. Render lists every environment variable from `render.yaml`. Fill in at least `GEMINI_API_KEY` and `DATABASE_URL`. The others can stay empty to use the defaults or to skip WhatsApp and Langfuse.
4. Deploy. When the health check passes, open the Render URL.

You can test the same image locally if you have Docker:

```powershell
docker build -t hisaabkitaab .
docker run --rm -p 8000:8000 --env-file .env hisaabkitaab
```

## Known limitations

- **No login.** Anyone who knows the URL can read and change the ledger. Add authentication before using real customer data on a public address.
- **One shop, one ledger.** There are no user accounts or multiple shops.
- **Gemini free plan limits.** About 15 requests per minute. When it is reached the API answers with a friendly "AI is busy, try again" message.
- **Prices are rough.** The built-in price list holds 25 items with typical prices, not live market rates. The reply always says when an amount came from the list. Unknown items or units always lead to a question.
- **Names depend on the AI.** The model may shorten a name (for example "ZZ Test Ravi" became "Ravi"). A name must match an existing customer, ignoring capitals and words like "ji".
- **Whole rupees only.** Amounts are stored as integers.
- **Reminders are not de-duplicated.** Asking for reminders twice drafts them twice. Reminders approved outside sending hours are not sent later by themselves.
- **Cloud API is untested here.** Sending through the WhatsApp Cloud API needs your own Meta business account and approved template. The code path follows the Cloud API documentation, but it was only tested with `wa.me` links.
- **Chat history is kept per browser.** The conversation id lives in the browser, so another device starts a new conversation (the ledger itself is shared).
