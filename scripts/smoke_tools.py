#!/usr/bin/env python3
"""Offline smoke test for tools (no LLM required)."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from goodfoods.tools import build_tool_server  # noqa: E402


def main() -> None:
    db = ROOT / "data" / "goodfoods.db"
    if not db.exists():
        import runpy

        runpy.run_path(str(ROOT / "scripts" / "seed_restaurants.py"), run_name="__main__")

    server = build_tool_server()
    tools = server.list_tools()
    assert len(tools) >= 8, tools
    print(f"tools/list → {len(tools)} tools")

    rec = server.call_tool(
        "recommend_restaurants",
        {"cuisine": "Italian", "area": "Koramangala", "party_size": 4, "occasion": "date night"},
    )
    assert not rec["isError"], rec
    recs = rec["structuredContent"]["recommendations"]
    assert recs, rec
    rid = recs[0]["restaurant"]["id"]
    print(f"recommend → top={recs[0]['restaurant']['name']} id={rid}")

    day = (date.today() + timedelta(days=(5 - date.today().weekday()) % 7 or 7)).isoformat()
    avail = server.call_tool(
        "check_availability",
        {"restaurant_id": rid, "date": day, "party_size": 4, "preferred_time": "19:30"},
    )
    assert not avail["isError"], avail
    slots = avail["structuredContent"]["slots"]
    assert slots, avail
    slot = slots[0]
    print(f"availability {day} → {len(slots)} slots, booking {slot}")

    booked = server.call_tool(
        "create_reservation",
        {
            "restaurant_id": rid,
            "guest_name": "Smoke Test",
            "party_size": 4,
            "date": day,
            "time": slot,
            "guest_phone": "+91-9999999999",
        },
    )
    assert not booked["isError"], booked
    code = booked["structuredContent"]["confirmation_code"]
    print(f"booked → {code}")

    got = server.call_tool("get_reservation", {"confirmation_code": code})
    assert got["structuredContent"]["found"]

    cancelled = server.call_tool("cancel_reservation", {"confirmation_code": code})
    assert cancelled["structuredContent"]["ok"]
    print("cancel → ok")
    print("SMOKE OK")


if __name__ == "__main__":
    main()
