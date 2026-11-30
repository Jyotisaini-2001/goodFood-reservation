# GoodFoods Reservation Agent — Use Case & Business Strategy

## Goal

Enable diners to discover, compare, and book tables across GoodFoods locations through a natural conversation — replacing phone holds, fragmented Google Maps hopping, and inconsistent host-stand experiences with one intelligent booking assistant.

## Long Term Goal

Position GoodFoods as the default “book-by-chat” restaurant brand in the city: a proprietary guest graph + availability fabric that powers reservations, waitlists, upsells (events, tasting menus), and eventually a white-label platform for other multi-location F&B brands.

## Success Criteria — What Makes This Bot Successful

| Metric | Target (90 days) | Why it matters |
|--------|------------------|----------------|
| Booking completion rate | ≥ 55% of chats that express booking intent | Core conversion |
| Avg. time-to-book | < 90 seconds from first message | Beats phone (3–8 min) |
| No-show rate | ↓ 20% vs phone bookings (via confirmations + easy modify/cancel) | Direct revenue recovery |
| Recommendation acceptance | ≥ 40% of users who get suggestions pick one | Trust in advice |
| CSAT / thumbs-up | ≥ 4.3 / 5 | Experience quality |
| Containment | ≥ 70% of reservation inquiries fully resolved in-bot | Labor savings |

---

## Use Case (~100 words)

A guest opens the GoodFoods chat and says what they want — “Italian for 4 this Saturday near Koramangala, outdoor if possible.” The agent clarifies constraints only when needed, searches live inventory across ~80 locations, recommends 2–3 fits with cuisine, capacity, ambience, and distance rationale, then books a table after confirming name, party size, date/time, and contact. Guests can modify or cancel in the same thread. Hosts see confirmed covers in a shared store. The bot owns intent detection via LLM tool-calling (not keyword routers), so phrasing like “date night, quiet, vegetarian-friendly” still lands the right venue.

---

## Key Steps (End-User Facing Bot Flow)

1. **Greet & understand** — Guest states occasion, party size, area, cuisine, or date/time in free text.
2. **Clarify lightly** — Only ask for missing must-haves (date, party size, city area) if not already given.
3. **Discover & recommend** — Bot returns ranked venues with why-this-fits (cuisine, capacity, rating, vibe).
4. **Check availability** — Guest picks a place/time; bot confirms open slots.
5. **Book** — Collect name + phone/email; create reservation; return confirmation code.
6. **Manage** — Later: “move my booking to 8pm” / “cancel GF-1842” in the same chat.
7. **Recover gracefully** — If full, suggest alternates (nearby location, nearby time, waitlist note).

---

## State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Understanding: user message
    Understanding --> Clarifying: missing date / party / area
    Clarifying --> Understanding: user answers
    Understanding --> Recommending: enough constraints
    Recommending --> CheckingAvailability: user selects venue/time
    CheckingAvailability --> CollectingGuestInfo: slot free
    CheckingAvailability --> Recommending: slot full → alternatives
    CollectingGuestInfo --> Booking: name + contact ready
    Booking --> Confirmed: reservation created
    Confirmed --> Managing: modify / cancel request
    Managing --> Confirmed: update applied
    Managing --> Idle: cancelled
    Confirmed --> Idle: done / new search
    Understanding --> Managing: user quotes confirmation code
```

---

## Bot Features

### Specs customers care about
- Natural-language booking (no forms-first UX)
- Multi-location search with recommendations + rationale
- Real-time availability & instant confirmation code
- Modify / cancel without calling the restaurant
- Dietary / occasion / ambience preferences honored in ranking

### Knowledge bases (KBs)
- Restaurant catalog (cuisine, capacity, ambience, area, rating, price band)
- House policies (cancellation window, max party size, kids/pets, parking)
- FAQ snippets (dress code, parking, accessibility) — served via `lookup_policy` tool

### Tools needed? **Yes**
| Tool | Purpose | Difficulty |
|------|---------|------------|
| `search_restaurants` | Filter catalog by cuisine/area/capacity/vibe | 🟢 |
| `recommend_restaurants` | Ranked suggestions with scoring rationale | 🟡 |
| `check_availability` | Open slots for date/party | 🟡 |
| `create_reservation` | Persist booking + confirmation code | 🟡 |
| `get_reservation` / `modify_reservation` / `cancel_reservation` | Lifecycle | 🟡 |
| `lookup_policy` | KB / policy answers | 🟢 |

### Languages
- **v1:** English  
- **v1.5:** Hinglish / Hindi (high city demand) — 🟡  
- **Later:** Tamil, Kannada for South India expansion — 🔴

### New / stretch features requested by challenge
- Recommendation engine (not just search) — 🟡  
- LLM-driven intent via tool calling (no hardcoded routers) — 🟡  
- MCP-style tool protocol (discover + invoke) — 🟡  
- 50–100 seeded locations — 🟢

### Integrations needed
| Integration | Purpose | Difficulty |
|-------------|---------|------------|
| LLM API (Groq / OpenAI-compatible, Llama-class) | Reasoning + tool calls | 🟢 |
| SQLite (local) → Postgres later | Inventory + reservations | 🟢 |
| SMS / WhatsApp / email (confirmations) | Reduce no-shows | 🟡 |
| POS / table-mgmt (SevenRooms, Toast, Petpooja) | Live covers | 🔴 |
| Maps / geocoding | Distance-aware ranking | 🟡 |
| Analytics (booking funnel) | ROI dashboards | 🟡 |

---

## Scale Up / Rollout Strategy

| Phase | Scope | Duration | Gate |
|-------|-------|----------|------|
| **0 — Shadow** | Internal staff booking via Streamlit; synthetic inventory | 1–2 weeks | ≥80% happy-path success on golden scripts |
| **1 — Pilot** | 5 flagship locations, QR on table tents, English only | 3–4 weeks | Completion ≥45%, CSAT ≥4.0 |
| **2 — City** | All locations; WhatsApp channel; Hindi/Hinglish | 6–8 weeks | Containment ≥70%, no-show ↓15% |
| **3 — Platform** | Waitlist, events, loyalty; POS sync | Quarter | White-label readiness |

**Test plan:** golden conversation suite (party sizes, sold-out nights, cancel/modify, ambiguous cuisine), load test on availability reads, host acceptance testing at pilot stores.

**Stakeholders:** COO (ops owner), brand marketing (guest voice), store GMs (inventory truth), IT (integrations), finance (ROI), legal (PII / consent).

---

## Key Challenges

1. **Inventory truth** — Soft holds vs overbooking; sync lag with POS.
2. **Ambiguous intent** — “Somewhere nice for mom” needs preference elicitation without interrogation.
3. **Trust** — Guests must believe the confirmation is real (code + SMS).
4. **Peak load** — Friday 7pm spikes; need idempotent booking.
5. **Privacy** — Phone/email retention and consent for reminders.

---

## Business Problems & Opportunities Beyond Basic Reservations

| Problem | Opportunity |
|---------|-------------|
| Empty weekday seats | Proactive “slow night” offers via the same agent |
| High no-shows | Reminder + easy cancel → release inventory early |
| Uneven location popularity | Soft steer to sister locations with similar cuisine |
| Hosts answering “do you have vegan?” | Policy KB + dietary tags in recommendations |
| Marketing CAC on delivery apps | Own the booking relationship; zero commission |

**Measurable ROI (illustrative, 20-location pilot):**
- Recover 8 no-shows/week × ₹2,500 avg check × 20 locs ≈ **₹3.2L/month**
- Divert 30% of phone booking labor (~0.5 FTE/location) → **ops savings**
- Upsell tasting nights / wine pairings in-chat → **+3–5% attach rate**

---

## Vertical Expansion

| Vertical | Adaptation |
|----------|------------|
| Other restaurant chains | Swap catalog + policy KB; same agent + tools |
| Salons / spas | Party size → service duration; tables → chairs/rooms |
| Clinics (non-emergency) | Specialty instead of cuisine; provider availability |
| Coworking / event spaces | Capacity + AV amenities as filters |
| Hotel F&B | Cross-property dining + room-charge settlement |

Same MCP tool surface (`search` / `availability` / `book` / `modify`) maps cleanly across appointment-style domains.

---

## Unique Competitive Advantages (2–3)

1. **Conversation-native multi-location brain** — One thread books any GoodFoods site with ranked rationale, not a brittle form wizard per outlet.
2. **Protocol-first tools (MCP-style)** — Tools are discoverable and swappable; POS or WhatsApp channels plug in without rewriting the agent loop.
3. **Preference memory → guest graph** — Occasion, diet, and neighborhood patterns compound into personalization and weekday yield management competitors don’t get from OpenTable-style widgets alone.

---

## Potential Customers & Positioning

- **Primary:** GoodFoods (multi-location casual + premium dining)
- **Adjacent buyers:** Regional chains (20–200 outlets), cloud-kitchen brands launching dine-in, hotel groups with multi-outlet F&B
- **Positioning line:** *“The chat that fills every GoodFoods table — and learns which table each guest actually wants.”*
