from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from goodfoods.mcp import MCPToolServer
from goodfoods.tools import build_tool_server


def test_mcp_list_and_jsonrpc():
    server = build_tool_server()
    assert isinstance(server, MCPToolServer)
    listed = server.list_tools()
    names = {t["name"] for t in listed}
    assert "recommend_restaurants" in names
    assert "create_reservation" in names

    rpc = server.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert "result" in rpc
    assert len(rpc["result"]["tools"]) == len(listed)


def test_recommend_and_book_roundtrip():
    server = build_tool_server()
    rec = server.call_tool(
        "recommend_restaurants",
        {"cuisine": "Italian", "party_size": 2, "occasion": "romantic"},
    )
    assert not rec["isError"]
    restaurant = rec["structuredContent"]["recommendations"][0]["restaurant"]
    day = (date.today() + timedelta(days=3)).isoformat()
    avail = server.call_tool(
        "check_availability",
        {"restaurant_id": restaurant["id"], "date": day, "party_size": 2},
    )
    slot = avail["structuredContent"]["slots"][0]
    booked = server.call_tool(
        "create_reservation",
        {
            "restaurant_id": restaurant["id"],
            "guest_name": "Unit Guest",
            "party_size": 2,
            "date": day,
            "time": slot,
        },
    )
    assert booked["structuredContent"]["ok"]
    code = booked["structuredContent"]["confirmation_code"]
    assert code.startswith("GF-")
