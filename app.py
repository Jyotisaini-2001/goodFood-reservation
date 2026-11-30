"""GoodFoods reservation assistant — guest-facing Streamlit UI."""

from __future__ import annotations

import html
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

from goodfoods.agent import ReservationAgent  # noqa: E402
from goodfoods.agent.llm import ChatLLM  # noqa: E402
from goodfoods.db import connect, rows_to_dicts  # noqa: E402
from goodfoods.tools import build_tool_server  # noqa: E402

st.set_page_config(
    page_title="GoodFoods Reservations",
    page_icon="🍽",
    layout="centered",
    initial_sidebar_state="collapsed",
)

WELCOME = (
    "Hi — I’m the GoodFoods booking assistant. "
    "Tell me the occasion, area, cuisine, and party size, and I’ll help you find and book a table."
)

SUGGESTIONS = [
    {
        "label": "Date night",
        "prompt": "Italian for 4 this Saturday in Koramangala, somewhere romantic.",
    },
    {
        "label": "Family dinner",
        "prompt": "What do you recommend for a family of 6 in Whitefield?",
    },
    {
        "label": "Browse places",
        "prompt": "Which neighborhoods and cuisines do you have?",
    },
    {
        "label": "Cancellation policy",
        "prompt": "What is your cancellation policy?",
    },
]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@700;800&family=Source+Sans+3:wght@400;600;700&display=swap');

:root {
  --forest: #1F3D2B;
  --sand: #E8DCC4;
  --lemon: #F2EA1E;
  --ink: #1F3D2B;
  --paper: #FFFDF8;
  --line: #d9ceb8;
  --page: #F3EFE4;
}

section[data-testid="stSidebar"],
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapseButton"],
#MainMenu, [data-testid="stToolbar"], .stDeployButton, [data-testid="stDecoration"] {
  display: none !important;
}
header[data-testid="stHeader"] { background: transparent !important; }

html, body, [data-testid="stAppViewContainer"], .stApp {
  background: var(--page) !important;
  color: var(--ink);
  font-family: 'Source Sans 3', sans-serif !important;
}

.block-container {
  max-width: 760px !important;
  padding-top: 1.4rem !important;
  padding-bottom: 7.5rem !important;
}

.brand { margin-bottom: 0.85rem; }
.brand .name {
  font-family: Archivo, sans-serif !important;
  font-weight: 800;
  font-size: 2.35rem;
  letter-spacing: -0.04em;
  color: var(--forest);
  line-height: 1;
  margin: 0;
}
.brand .line {
  margin-top: 0.5rem;
  font-size: 1.02rem;
  color: #3f5348;
  max-width: 34rem;
  line-height: 1.45;
}

.section-label {
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--forest);
  margin: 0.75rem 0 0.45rem 0;
}

.composer-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin: 0.85rem 0 0.55rem 0;
}
.composer-meta span {
  background: var(--forest);
  color: #FFFDF8;
  border-radius: 999px;
  padding: 0.3rem 0.7rem;
  font-size: 0.8rem;
  font-weight: 700;
}
.composer-meta span.accent {
  background: var(--lemon);
  color: var(--forest);
}

.booking-row {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.65rem 0.8rem;
  margin-bottom: 0.4rem;
  font-size: 0.9rem;
}
.booking-row .code { font-weight: 700; color: var(--forest); }
.booking-row .meta { color: #4d6358; margin-top: 0.15rem; }
.booking-row .badge {
  display: inline-block;
  margin-top: 0.3rem;
  font-size: 0.65rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  border-radius: 999px;
  padding: 0.12rem 0.45rem;
  background: var(--lemon);
  color: var(--forest);
}
.booking-row .badge.cancelled { background: #e7e0d2; }

div[data-testid="stHorizontalBlock"] button {
  background: var(--lemon) !important;
  color: var(--forest) !important;
  border: none !important;
  border-radius: 999px !important;
  font-weight: 700 !important;
  min-height: 40px !important;
}
div[data-testid="stHorizontalBlock"] button p,
div[data-testid="stHorizontalBlock"] button span {
  color: var(--forest) !important;
}

[data-testid="stChatMessage"] {
  background: var(--paper) !important;
  border: 1px solid var(--line) !important;
  border-radius: 14px !important;
}
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li {
  color: var(--ink) !important;
  overflow-wrap: anywhere;
  word-break: break-word;
}

[data-testid="stChatInput"] > div {
  background: var(--paper) !important;
  border: 1.5px solid var(--forest) !important;
  border-radius: 14px !important;
}
[data-testid="stChatInput"] textarea {
  color: var(--ink) !important;
  background: var(--paper) !important;
}

@media (max-width: 640px) {
  .brand .name { font-size: 1.85rem; }
  div[data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
  div[data-testid="stHorizontalBlock"] > div {
    min-width: calc(50% - 0.35rem) !important;
    flex: 1 1 42% !important;
  }
}
</style>
"""


@st.cache_resource
def get_agent() -> ReservationAgent:
    return ReservationAgent(llm=ChatLLM(), server=build_tool_server())


def ensure_db() -> None:
    db = ROOT / "data" / "goodfoods.db"
    if not db.exists():
        import subprocess

        subprocess.check_call([sys.executable, str(ROOT / "scripts" / "seed_restaurants.py")])


def reset_chat() -> None:
    st.session_state.messages = agent.new_messages()
    st.session_state.chat_ui = [{"role": "assistant", "content": WELCOME}]
    st.session_state.pop("pending_prompt", None)


def run_turn(prompt: str) -> None:
    st.session_state.chat_ui.append({"role": "user", "content": prompt})
    with st.spinner("One moment…"):
        turn = agent.run(prompt, history=st.session_state.messages)
    st.session_state.chat_ui.append({"role": "assistant", "content": turn.assistant_text})
    st.session_state.messages = turn.messages


ensure_db()
agent = get_agent()
st.markdown(CSS, unsafe_allow_html=True)

with connect() as conn:
    n_locations = conn.execute("SELECT COUNT(*) AS c FROM restaurants").fetchone()["c"]
    recent = rows_to_dicts(
        conn.execute(
            """
            SELECT confirmation_code, guest_name, reservation_date, reservation_time, status
            FROM reservations
            ORDER BY id DESC
            LIMIT 8
            """
        ).fetchall()
    )

llm = ChatLLM()

if "messages" not in st.session_state:
    st.session_state.messages = agent.new_messages()
if "chat_ui" not in st.session_state:
    st.session_state.chat_ui = [{"role": "assistant", "content": WELCOME}]

# Header
st.markdown(
    """
<div class="brand">
  <p class="name">GoodFoods</p>
  <p class="line">Reserve a table across our Bengaluru restaurants by chat.</p>
</div>
""",
    unsafe_allow_html=True,
)

# Conversation history lives here — scroll up to re-read earlier messages
st.markdown('<p class="section-label">Conversation</p>', unsafe_allow_html=True)
for msg in st.session_state.chat_ui:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Booking history (persists across clears)
st.markdown('<p class="section-label">Your bookings</p>', unsafe_allow_html=True)
if recent:
    for r in recent[:5]:
        status = (r["status"] or "confirmed").lower()
        st.markdown(
            f"""
<div class="booking-row">
  <div class="code">{html.escape(r['confirmation_code'])}</div>
  <div class="meta">{html.escape(r['guest_name'])} · {html.escape(r['reservation_date'])} {html.escape(r['reservation_time'])}</div>
  <span class="badge {html.escape(status)}">{html.escape(status)}</span>
</div>
""",
            unsafe_allow_html=True,
        )
else:
    st.caption("No bookings yet. After you reserve, the confirmation will show up here.")

# Options stay visible, placed just above the chat field
st.markdown(
    f"""
<div class="composer-meta">
  <span>{n_locations} locations</span>
  <span class="accent">{'Open for booking' if llm.configured else 'Assistant offline'}</span>
</div>
""",
    unsafe_allow_html=True,
)
st.markdown('<p class="section-label">Quick start</p>', unsafe_allow_html=True)
cols = st.columns(len(SUGGESTIONS))
for col, item in zip(cols, SUGGESTIONS):
    with col:
        if st.button(item["label"], use_container_width=True, key=f"s_{item['label']}"):
            st.session_state.pending_prompt = item["prompt"]

pending = st.session_state.pop("pending_prompt", None)
typed = st.chat_input("Ask to find a restaurant or book a table…")
prompt = pending or typed
if prompt:
    run_turn(prompt)
    st.rerun()

if st.button("Clear chat"):
    reset_chat()
    st.rerun()
