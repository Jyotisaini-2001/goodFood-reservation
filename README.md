# GoodFoods Reservation Agent

Cairn Host is a conversational reservation assistant for GoodFoods, a multi-location restaurant group in Bengaluru. A guest describes an occasion, neighborhood, cuisine, or party size in plain language. The model decides what to do, calls tools for real inventory, and books, changes, or cancels a table. The agent is written from scratch (HTTP client + tool loop). It does not use LangChain.

The business case lives in [`docs/USE_CASE.md`](docs/USE_CASE.md). This README is the operator guide.

## Setup

Requirements: Python 3.11+ (3.9 works for the local venv already created here) and an API key for any OpenAI-compatible chat endpoint that supports tool calling.

```bash
cd /Users/jyotisaini/Desktop/learn/goodfoods-reservation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_restaurants.py
streamlit run app.py
```

The seed script writes `data/goodfoods.db` (80 locations), `data/restaurants.json`, and `data/policies.json`. Re-running it rebuilds the database and clears reservations.

### Environment

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `GEMINI_API_KEY` | One key is enough | — | Same key as Cairn. Uses Gemini's OpenAI-compatible endpoint |
| `GOOGLE_API_KEY` | Alternative to the Gemini key | — | Accepted if `GEMINI_API_KEY` is unset |
| `GROQ_API_KEY` | Alternative | — | Used only when no Gemini key is set |
| `LLM_API_KEY` | Alternative | — | Explicit key. Pair it with `LLM_BASE_URL` and `LLM_MODEL` |
| `LLM_BASE_URL` | No | Gemini or Groq URL, from which key is set | Chat completions base URL |
| `LLM_MODEL` | No | `gemini-flash-lite-latest` or `llama-3.1-8b-instant` | Model id on that host |
| `GOODFOODS_DB` | No | `data/goodfoods.db` | SQLite path |

The same `GEMINI_API_KEY` Cairn uses works here. Cairn talks to Gemini through its native SDK. This app speaks the OpenAI chat format, so the key is sent to Google's OpenAI-compatible endpoint (`generativelanguage.googleapis.com/v1beta/openai`) with `gemini-flash-lite-latest`. That path was checked: the model replies and emits `recommend_restaurants` tool calls. Groq is optional. Any other OpenAI-compatible host works if you set `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL`.

Examples:

```bash
# Gemini — same variable Cairn already has
GEMINI_API_KEY=...

# OpenAI
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini

# Local OpenAI-compatible server (vLLM, llama.cpp, Ollama's OpenAI shim)
LLM_API_KEY=local
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=llama3.1:8b
```

The key is a password for the model provider. It is read from `.env` at startup and sent only as `Authorization: Bearer …` to that provider. It is listed in `.gitignore`. Inventory and bookings stay in local SQLite.

### Checks without a key

Tool behavior does not need a model:

```bash
source .venv/bin/activate
python scripts/smoke_tools.py
PYTHONPATH=src python -m pytest tests/ -q
```

The Streamlit sidebar shows whether a key is loaded. Chat replies need a key. Search, recommend, and booking tools do not.

## How the agent works

```
Guest (Streamlit)
    → ReservationAgent
        → ChatLLM  (OpenAI-compatible /chat/completions + tools)
        → MCPToolServer.tools/call
        → SQLite (restaurants, reservations) and policies.json
    → reply + tool trace in the UI
```

The model is not routed by keywords. Each turn it receives the system prompt, the conversation, and the tool schemas. It either answers or emits `tool_calls`. The loop runs those calls, appends the JSON results as `role: tool` messages, and asks the model again (up to 6 rounds).

Tools:

| Tool | When the model should use it |
|------|-------------------------------|
| `recommend_restaurants` | Occasion or preferences (“date night”, “quiet”, “family of 6”) |
| `search_restaurants` | Explicit filters (cuisine, area, capacity, dietary, price) |
| `list_areas_and_cuisines` | “What areas / cuisines do you have?” |
| `check_availability` | A chosen restaurant, date, and party size |
| `create_reservation` | Name plus phone or email, after a free slot |
| `get_reservation` | Lookup by `GF-……` code |
| `modify_reservation` | Change date, time, or party size |
| `cancel_reservation` | Cancel by code |
| `lookup_policy` | Cancellation, kids, parking, dress code, max party |

Ranking in `recommend_restaurants` is deterministic: rating, cuisine match, area match, capacity, ambience, dietary tags, and a small occasion map (date → romantic, family → family, business → quiet). The model explains those reasons; it does not invent venues.

Capacity is soft: confirmed `party_size` values for the same restaurant, date, and time are summed and compared with the location’s seating capacity.

## Prompt engineering

The system prompt is in `src/goodfoods/agent/prompts.py`. Design choices:

1. **Role, not a script.** The model is “Cairn Host,” a concierge for ~80 Bengaluru outlets. The prompt states the job (discover, recommend, book, change, cancel) and leaves intent to the tool schemas.
2. **Grounding rule.** Restaurant names, slots, and confirmation codes must come from tool results. This is the main guard against hallucinated bookings.
3. **Tool preference, not a router.** Recommend for occasions; search for filters; list areas when the catalog itself is the question. The model still chooses. There is no `if "book" in text` branch.
4. **Booking checklist.** Before `create_reservation`, the prompt requires restaurant, `YYYY-MM-DD`, `HH:MM`, party size, guest name, and phone or email. At most one or two questions per turn, so the chat does not become a form.
5. **Date grounding.** `build_system_prompt()` appends today’s date so “Saturday” and “tomorrow” can be resolved before a tool call.
6. **Recovery.** A full slot should trigger another availability or recommendation call, not an apology with made-up times.
7. **Voice.** Short, warm, scannable. Tool names stay internal unless the guest asks how the assistant works.
8. **Sampling.** Temperature is `0.3` so tool arguments stay stable while replies stay natural.
9. **Failure copy.** Missing key, HTTP errors, and the 6-step tool cap return a plain explanation instead of a stack trace in the chat.

Schemas carry the rest of the contract: required fields, date and time formats, and one-line descriptions the model sees as the function list.

## Example conversations

These are the journeys the prompt and tools are built for. Names and codes below match the tool contract (`GF-` plus six characters). Live wording varies with the model.

### 1. Recommend, then book

**Guest:** Italian for 4 this Saturday in Koramangala, somewhere romantic.

**Host:** Calls `recommend_restaurants` with cuisine, area, party size, and occasion. Returns two or three venues with rating, vibe, and why they fit. Asks which to book and for a time.

**Guest:** The first one, 7:30. Name is Ananya, phone 9845011122.

**Host:** Resolves Saturday to a date, calls `check_availability`, then `create_reservation`. Replies with the restaurant, date, 19:30, party of 4, and a code such as `GF-4K2M9Q`.

### 2. Browse the catalog

**Guest:** What neighborhoods and cuisines do you have?

**Host:** Calls `list_areas_and_cuisines` and answers from that list (Koramangala, Indiranagar, Whitefield, Italian, South Indian, and the rest of the seed).

**Guest:** South Indian, family, party of 6, Whitefield.

**Host:** Calls `recommend_restaurants` or `search_restaurants` with those filters and offers venues whose capacity is at least 6.

### 3. Policy question, no booking

**Guest:** Can I cancel the morning of? And is there parking in Indiranagar?

**Host:** Calls `lookup_policy` for `cancellation` and `parking`. States the two-hour free-cancel window and weekend valet at Indiranagar and Koramangala. Does not invent a reservation.

### 4. Change and cancel

**Guest:** Move GF-4K2M9Q to 8:30.

**Host:** Calls `modify_reservation`. If 20:30 is free, confirms the same code with the new time. If it is full, returns alternate slots from the tool and asks which to use.

**Guest:** Cancel it.

**Host:** Calls `cancel_reservation` and confirms the table is released.

### 5. Sold out and too large

**Guest:** Book a table for 40 tonight at the smallest cafe.

**Host:** Search or recommend will drop locations under that party size. If every match is too small, the reply points at larger rooms or the policy that parties over 12 should call for private dining (`lookup_policy` topic `max_party`). It does not confirm a booking the capacity check would reject.

## Business strategy summary

Full write-up: [`docs/USE_CASE.md`](docs/USE_CASE.md).

**Goal.** Replace phone holds and tab-hopping with one chat that finds a GoodFoods table and confirms it.

**Long-term goal.** Own the guest relationship: reminders, weekday yield, events, then a white-label booking agent for other multi-site hospitality brands.

**Success (90 days).** Booking completion at least 55% of chats with booking intent, under 90 seconds to book, no-shows down 20% versus phone, recommendation acceptance at least 40%, CSAT at least 4.3/5, and at least 70% of reservation questions resolved in the bot.

**Rollout.** Staff shadow on synthetic inventory, then 5 flagship stores, then all city locations plus WhatsApp and Hindi, then POS sync and events.

**Beyond reservations.** Slow-night offers, early release of cancelled covers, steering demand to quieter sister sites, and answering diet and parking questions without a host.

**Illustrative ROI (20 locations).** About ₹3.2 lakh a month from recovering 8 no-shows a week per location at a ₹2,500 check, plus host-stand time returned to the floor.

**Expansion.** Same tool surface (search, availability, book, change) maps to salons, clinics, coworking, and hotel dining by swapping the catalog.

**Advantages.** One thread across every location, tools that can be swapped when a POS arrives, and a preference history phone bookings never store.

## Assumptions

- Bengaluru is the only city. Areas, phones, and addresses in the seed are synthetic.
- One time zone and a fixed slot grid (hourly and half-hourly, 12:00–22:30), clipped to each location’s open hours.
- A booking holds seats equal to `party_size` until the location capacity is reached. There is no table-level floor plan.
- Phone or email is collected for the record. SMS, email, and WhatsApp are not sent.
- English only in the prompt. Hindi and Hinglish are a later rollout, not a current behavior.
- “Today” is the server’s local date, passed into the system prompt.
- The guest is acting for their own party. There is no login or account.
- Policies in `data/policies.json` are the source of truth for cancellation, kids, parking, dress, and large parties.

## Limitations

- Chat needs a tool-calling model. A keyless run can still exercise tools via `scripts/smoke_tools.py`.
- The tool host follows MCP’s `tools/list` and `tools/call` shape, including a small JSON-RPC shim, inside this process. It is not a standalone MCP server and it does not speak Agent-to-Agent.
- With Cairn’s key, the model is `gemini-flash-lite-latest` through Google’s OpenAI-compatible endpoint. Groq’s `llama-3.1-8b-instant` remains available if `GROQ_API_KEY` is set and no Gemini key is. Llama 3.3’s widely available checkpoint is 70B, so either small model fits the brief (“or similar”).
- Small models sometimes skip a required argument or answer before calling a tool. The loop and the grounding rule reduce that; they do not remove it.
- No payment, waitlist, deposits, or loyalty.
- No live map or distance. “Near Koramangala” is a neighborhood string match.
- Concurrency is SQLite-level. Two simultaneous bookings for the last seats can race.
- Modifying a reservation briefly marks it `pending_modify` while capacity is rechecked.

## Future enhancements

- Official MCP server process so another client can attach to the same tools.
- WhatsApp or SMS confirmation, and a reminder that cuts no-shows.
- Hindi and Hinglish prompts and replies.
- POS or table-management sync so covers match the host stand.
- Guest memory (diet, usual neighborhood) with consent.
- Waitlist and weekday offer tools on the same agent loop.
- Idempotency keys and a stricter transaction around the last open seats.

## Layout

| Piece | Path |
|-------|------|
| Strategy | [`docs/USE_CASE.md`](docs/USE_CASE.md) |
| Streamlit UI | `app.py` |
| System prompt | `src/goodfoods/agent/prompts.py` |
| Agent loop | `src/goodfoods/agent/loop.py` |
| LLM client | `src/goodfoods/agent/llm.py` |
| MCP-style tool server | `src/goodfoods/mcp/server.py` |
| Reservation tools | `src/goodfoods/tools/reservation_tools.py` |
| Seed | `scripts/seed_restaurants.py` |
| Offline smoke test | `scripts/smoke_tools.py` |
