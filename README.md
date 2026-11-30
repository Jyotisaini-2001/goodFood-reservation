# GoodFoods Reservation Agent

Conversational AI for **GoodFoods**, a multi-location restaurant chain. Guests find, compare, and book tables by chat. Built end-to-end for the restaurant reservation challenge: business strategy + working agent (no LangChain).
Here is the Video Link : https://www.loom.com/share/67a40379bf14473b9facc7de4bc24831

## Challenge requirements (what was asked)

### Part 1 — Solution design & business strategy (40%)

Use-case document covering:

- Goal / long-term goal / success criteria  
- ~100-word use case  
- End-user bot flow  
- State transition diagram (Mermaid)  
- Bot features (KBs, tools, languages, difficulty, integrations)  
- Scale-up / rollout  
- Key challenges, ROI, vertical expansion, competitive advantages  

**Delivered in:** [`docs/USE_CASE.md`](docs/USE_CASE.md)

### Part 2 — Technical implementation (60%)

| Ask | Delivered |
|-----|-----------|
| Frontend (Streamlit or similar) | `app.py` — guest booking chat |
| 50–100 restaurant locations | 80 seeded locations (cuisine, capacity, area, ambience, etc.) |
| Recommendations | `recommend_restaurants` tool + ranking |
| Small LLM via API (llama-class or similar) | OpenAI-compatible client; Groq / Gemini / any tool-calling host |
| LLM determines intent (not hardcoded routing) | Agent tool-calling loop |
| MCP / A2A or similar | MCP-style `tools/list` + `tools/call` (+ JSON-RPC shim) |
| Build from scratch (no LangChain) | `httpx` + hand-rolled agent |

## Quick start

```bash
cd goodfoods-reservation   # or your local path
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # add an API key
python scripts/seed_restaurants.py
streamlit run app.py
```

Open http://localhost:8501

### Environment

Set **one** of these in `.env`:

```bash
# Groq (example used in this project)
LLM_API_KEY=gsk_...
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-20b

# Or Gemini (OpenAI-compatible endpoint)
# GEMINI_API_KEY=...
# LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
# LLM_MODEL=gemini-flash-lite-latest

# Or any other OpenAI-compatible host
# LLM_API_KEY=...
# LLM_BASE_URL=https://api.openai.com/v1
# LLM_MODEL=gpt-4o-mini
```

| Variable | Purpose |
|----------|---------|
| `LLM_API_KEY` | Preferred explicit key (highest priority) |
| `LLM_BASE_URL` | Chat completions base URL |
| `LLM_MODEL` | Model id on that host |
| `GROQ_API_KEY` | Used if `LLM_API_KEY` / Gemini keys are unset |
| `GEMINI_API_KEY` / `GOOGLE_API_KEY` | Gemini fallback |
| `GOODFOODS_DB` | Optional SQLite path (default `data/goodfoods.db`) |

Do not commit `.env`. Inventory and bookings stay in local SQLite.

### Offline checks (no LLM key)

```bash
python scripts/smoke_tools.py
PYTHONPATH=src python -m pytest tests/ -q
```

## Architecture

```
Guest (Streamlit)
  → ReservationAgent
      → ChatLLM (OpenAI-compatible /chat/completions + tools)
      → MCPToolServer (tools/list · tools/call)
      → SQLite restaurants + reservations, policies.json
  → guest reply
```

Intent is **not** keyword-routed. The model receives the system prompt, history, and tool schemas; it answers or emits `tool_calls`. The loop executes tools and continues (up to 6 rounds).

### Tools

| Tool | Role |
|------|------|
| `recommend_restaurants` | Ranked suggestions with reasons |
| `search_restaurants` | Filter by cuisine, area, capacity, etc. |
| `list_areas_and_cuisines` | Catalog overview |
| `check_availability` | Open slots for date + party size |
| `create_reservation` | Book + confirmation code (`GF-……`) |
| `get_reservation` / `modify_reservation` / `cancel_reservation` | Lifecycle |
| `lookup_policy` | Cancellation, parking, dress code, etc. |

## Prompt engineering

System prompt: `src/goodfoods/agent/prompts.py`

- Role: GoodFoods reservation assistant (not a scripted form)  
- Grounding: never invent venues, slots, or confirmation codes — only tool results  
- Prefer recommend for occasions; search for filters  
- Ask at most 1–2 clarifying questions per turn  
- Resolve relative dates using today’s date injected into the prompt  
- No markdown tables (mobile-safe bullet lists)  
- Temperature `0.3` for stable tool arguments  

## Example guest journeys

1. **Recommend → book** — “Italian for 4 this Saturday in Koramangala, romantic” → pick time/name/phone → `GF-……`  
2. **Browse** — “Which neighborhoods and cuisines do you have?”  
3. **Policy** — cancellation / parking via `lookup_policy`  
4. **Modify / cancel** — by confirmation code  
5. **Edge** — party too large or slot full → alternates, no fake booking  

UI quick starts (short labels above the chat box): Date night, Family dinner, Browse places, Cancellation policy.

## Business strategy summary

Full doc: [`docs/USE_CASE.md`](docs/USE_CASE.md)

- **Goal:** One chat to discover and book any GoodFoods location  
- **Success (90 days):** completion rate, time-to-book, no-show reduction, CSAT, containment  
- **Rollout:** shadow → flagship pilot → city → platform  
- **Beyond booking:** yield on slow nights, sister-location steering, policy answers without a host  
- **Expansion:** same tool surface for salons, clinics, coworking, hotel F&B  
- **Advantages:** multi-location conversation, swappable MCP-style tools, guest preference memory path  

## Assumptions & limitations

- Restaurant catalog is **synthetic** demo data (Bengaluru-style areas/cuisines), not live Zomato/Google Places  
- Soft capacity (sum of party sizes vs location capacity); no table map  
- No SMS/WhatsApp/POS in v1  
- MCP-style protocol is in-process (not a separate MCP daemon / A2A network)  
- Guest UI does not show model IDs or raw tool JSON (tool calling still runs under the hood)  

## Project layout

| Path | Contents |
|------|----------|
| `docs/USE_CASE.md` | Part 1 strategy |
| `app.py` | Streamlit guest UI |
| `src/goodfoods/agent/` | Prompt, LLM client, tool loop |
| `src/goodfoods/mcp/` | MCP-style tool server |
| `src/goodfoods/tools/` | Reservation tools |
| `scripts/seed_restaurants.py` | Seed 80 locations |
| `scripts/smoke_tools.py` | Offline tool smoke test |
| `tests/` | Tool / MCP tests |
