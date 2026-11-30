"""Reservation domain tools registered on the MCP-style server."""

from __future__ import annotations

import json
import random
import string
from datetime import datetime
from pathlib import Path
from typing import Any

from goodfoods.db import connect, row_to_dict, rows_to_dicts
from goodfoods.mcp import MCPToolServer

ROOT = Path(__file__).resolve().parents[3]
POLICIES_PATH = ROOT / "data" / "policies.json"

# Assumed covers per booking for soft capacity (party_size summed).
SLOT_TIMES = [f"{h:02d}:00" for h in range(12, 23)] + [f"{h:02d}:30" for h in range(12, 22)]


def _load_policies() -> dict[str, str]:
    if POLICIES_PATH.exists():
        return json.loads(POLICIES_PATH.read_text(encoding="utf-8"))
    return {}


def _confirmation_code() -> str:
    return "GF-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def _booked_covers(restaurant_id: int, date: str, time: str) -> int:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(party_size), 0) AS covers
            FROM reservations
            WHERE restaurant_id = ?
              AND reservation_date = ?
              AND reservation_time = ?
              AND status = 'confirmed'
            """,
            (restaurant_id, date, time),
        ).fetchone()
    return int(row["covers"]) if row else 0


def _score_restaurant(
    r: dict[str, Any],
    *,
    cuisine: str | None,
    area: str | None,
    party_size: int | None,
    ambience: str | None,
    dietary: str | None,
    occasion: str | None,
) -> tuple[float, list[str]]:
    score = float(r["rating"]) * 10
    reasons: list[str] = [f"rated {r['rating']}★"]

    if cuisine and cuisine.lower() in r["cuisine"].lower():
        score += 25
        reasons.append(f"matches {r['cuisine']} cuisine")
    elif cuisine:
        score -= 5

    if area and area.lower() in r["area"].lower():
        score += 20
        reasons.append(f"in {r['area']}")

    if party_size:
        if r["capacity"] >= party_size:
            score += 15
            reasons.append(f"seats up to {r['capacity']}")
        else:
            score -= 40
            reasons.append("capacity too small")

    if ambience and ambience.lower() in r["ambience"].lower():
        score += 18
        reasons.append(f"{r['ambience']} vibe")

    if dietary:
        tags = r.get("dietary_tags") or ""
        if dietary.lower().replace(" ", "-") in tags.lower() or dietary.lower() in tags.lower():
            score += 12
            reasons.append(f"supports {dietary}")

    if occasion:
        occ = occasion.lower()
        mapping = {
            "date": "romantic",
            "romantic": "romantic",
            "anniversary": "romantic",
            "family": "family",
            "kids": "family",
            "business": "quiet",
            "party": "lively",
            "celebration": "lively",
            "outdoor": "outdoor",
            "rooftop": "rooftop",
        }
        for key, amb in mapping.items():
            if key in occ and amb in r["ambience"].lower():
                score += 15
                reasons.append(f"good for {occasion}")
                break

    return score, reasons


def build_tool_server() -> MCPToolServer:
    server = MCPToolServer(name="goodfoods-reservation")

    @server.tool(
        name="search_restaurants",
        description=(
            "Search GoodFoods restaurant locations by optional filters: "
            "cuisine, area/neighborhood, minimum capacity, ambience, dietary needs, price band. "
            "Use when the user wants to browse or filter venues."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "cuisine": {"type": "string", "description": "Cuisine type e.g. Italian, South Indian"},
                "area": {"type": "string", "description": "Neighborhood e.g. Koramangala, Indiranagar"},
                "min_capacity": {"type": "integer", "description": "Minimum seating capacity"},
                "ambience": {"type": "string", "description": "e.g. romantic, rooftop, family, quiet"},
                "dietary": {"type": "string", "description": "e.g. vegan, vegetarian-friendly, halal"},
                "price_band": {"type": "string", "description": "₹ to ₹₹₹₹"},
                "limit": {"type": "integer", "description": "Max results (default 8)"},
            },
        },
        readOnlyHint=True,
    )
    def search_restaurants(
        cuisine: str | None = None,
        area: str | None = None,
        min_capacity: int | None = None,
        ambience: str | None = None,
        dietary: str | None = None,
        price_band: str | None = None,
        limit: int = 8,
    ) -> dict[str, Any]:
        sql = "SELECT * FROM restaurants WHERE 1=1"
        params: list[Any] = []
        if cuisine:
            sql += " AND LOWER(cuisine) LIKE ?"
            params.append(f"%{cuisine.lower()}%")
        if area:
            sql += " AND LOWER(area) LIKE ?"
            params.append(f"%{area.lower()}%")
        if min_capacity:
            sql += " AND capacity >= ?"
            params.append(min_capacity)
        if ambience:
            sql += " AND LOWER(ambience) LIKE ?"
            params.append(f"%{ambience.lower()}%")
        if dietary:
            sql += " AND LOWER(dietary_tags) LIKE ?"
            params.append(f"%{dietary.lower()}%")
        if price_band:
            sql += " AND price_band = ?"
            params.append(price_band)
        sql += " ORDER BY rating DESC LIMIT ?"
        params.append(min(limit or 8, 20))

        with connect() as conn:
            rows = rows_to_dicts(conn.execute(sql, params).fetchall())
        return {"count": len(rows), "restaurants": rows}

    @server.tool(
        name="recommend_restaurants",
        description=(
            "Recommend the best GoodFoods venues for the guest's needs. "
            "Prefer this over raw search when the user asks what you suggest, "
            "or describes an occasion (date night, family, business) without naming a restaurant. "
            "Returns ranked options with reasons."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "cuisine": {"type": "string"},
                "area": {"type": "string"},
                "party_size": {"type": "integer"},
                "ambience": {"type": "string"},
                "dietary": {"type": "string"},
                "occasion": {
                    "type": "string",
                    "description": "e.g. date night, family dinner, birthday, business lunch",
                },
                "top_k": {"type": "integer", "description": "How many recommendations (default 3)"},
            },
        },
        readOnlyHint=True,
    )
    def recommend_restaurants(
        cuisine: str | None = None,
        area: str | None = None,
        party_size: int | None = None,
        ambience: str | None = None,
        dietary: str | None = None,
        occasion: str | None = None,
        top_k: int = 3,
    ) -> dict[str, Any]:
        with connect() as conn:
            all_rows = rows_to_dicts(conn.execute("SELECT * FROM restaurants").fetchall())

        scored: list[tuple[float, list[str], dict[str, Any]]] = []
        for r in all_rows:
            if party_size and r["capacity"] < party_size:
                continue
            s, reasons = _score_restaurant(
                r,
                cuisine=cuisine,
                area=area,
                party_size=party_size,
                ambience=ambience,
                dietary=dietary,
                occasion=occasion,
            )
            scored.append((s, reasons, r))

        scored.sort(key=lambda x: x[0], reverse=True)
        k = min(top_k or 3, 5)
        recommendations = []
        for s, reasons, r in scored[:k]:
            recommendations.append(
                {
                    "score": round(s, 1),
                    "reasons": reasons,
                    "restaurant": r,
                }
            )
        return {
            "count": len(recommendations),
            "recommendations": recommendations,
            "hint": "Present 2–3 options with reasons; ask which to book.",
        }

    @server.tool(
        name="check_availability",
        description=(
            "Check open reservation time slots for a restaurant on a date for a party size. "
            "restaurant_id is required (from search/recommend results)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "restaurant_id": {"type": "integer"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "party_size": {"type": "integer"},
                "preferred_time": {
                    "type": "string",
                    "description": "Optional HH:MM to prioritize nearby slots",
                },
            },
            "required": ["restaurant_id", "date", "party_size"],
        },
        readOnlyHint=True,
    )
    def check_availability(
        restaurant_id: int,
        date: str,
        party_size: int,
        preferred_time: str | None = None,
    ) -> dict[str, Any]:
        with connect() as conn:
            restaurant = row_to_dict(
                conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
            )
        if not restaurant:
            return {"error": f"Restaurant id {restaurant_id} not found"}

        if party_size > restaurant["capacity"]:
            return {
                "available": False,
                "error": f"Party of {party_size} exceeds capacity {restaurant['capacity']}",
                "restaurant": restaurant,
            }

        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            return {"error": "date must be YYYY-MM-DD"}

        open_h = int(restaurant["open_hour"])
        close_h = int(restaurant["close_hour"])
        available_slots: list[str] = []
        for t in sorted(set(SLOT_TIMES)):
            hour = int(t.split(":")[0])
            if hour < open_h or hour >= close_h:
                continue
            booked = _booked_covers(restaurant_id, date, t)
            if booked + party_size <= restaurant["capacity"]:
                available_slots.append(t)

        if preferred_time and preferred_time in available_slots:
            available_slots.remove(preferred_time)
            available_slots.insert(0, preferred_time)

        return {
            "available": len(available_slots) > 0,
            "restaurant": {"id": restaurant["id"], "name": restaurant["name"], "area": restaurant["area"]},
            "date": date,
            "party_size": party_size,
            "slots": available_slots[:12],
            "message": (
                f"{len(available_slots)} slots open"
                if available_slots
                else "No availability — suggest another time, date, or sister location"
            ),
        }

    @server.tool(
        name="create_reservation",
        description=(
            "Book a table. Requires restaurant_id, guest_name, party_size, date (YYYY-MM-DD), "
            "time (HH:MM). Optionally guest_phone, guest_email, notes. "
            "Returns a confirmation code like GF-XXXXXX."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "restaurant_id": {"type": "integer"},
                "guest_name": {"type": "string"},
                "party_size": {"type": "integer"},
                "date": {"type": "string"},
                "time": {"type": "string"},
                "guest_phone": {"type": "string"},
                "guest_email": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": ["restaurant_id", "guest_name", "party_size", "date", "time"],
        },
    )
    def create_reservation(
        restaurant_id: int,
        guest_name: str,
        party_size: int,
        date: str,
        time: str,
        guest_phone: str | None = None,
        guest_email: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        avail = check_availability(restaurant_id, date, party_size, preferred_time=time)
        if avail.get("error"):
            return avail
        if time not in avail.get("slots", []):
            return {
                "ok": False,
                "error": f"Time {time} not available on {date}",
                "alternate_slots": avail.get("slots", [])[:6],
            }

        code = _confirmation_code()
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO reservations (
                    confirmation_code, restaurant_id, guest_name, guest_phone, guest_email,
                    party_size, reservation_date, reservation_time, status, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?)
                """,
                (
                    code,
                    restaurant_id,
                    guest_name,
                    guest_phone,
                    guest_email,
                    party_size,
                    date,
                    time,
                    notes,
                ),
            )
            restaurant = row_to_dict(
                conn.execute("SELECT name, area, address, phone FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
            )

        return {
            "ok": True,
            "confirmation_code": code,
            "restaurant": restaurant,
            "guest_name": guest_name,
            "party_size": party_size,
            "date": date,
            "time": time,
            "message": f"Reservation confirmed. Code {code}. Show this at the host stand.",
        }

    @server.tool(
        name="get_reservation",
        description="Look up a reservation by confirmation code (e.g. GF-ABC123).",
        input_schema={
            "type": "object",
            "properties": {"confirmation_code": {"type": "string"}},
            "required": ["confirmation_code"],
        },
        readOnlyHint=True,
    )
    def get_reservation(confirmation_code: str) -> dict[str, Any]:
        with connect() as conn:
            row = conn.execute(
                """
                SELECT r.*, rest.name AS restaurant_name, rest.area, rest.address
                FROM reservations r
                JOIN restaurants rest ON rest.id = r.restaurant_id
                WHERE UPPER(r.confirmation_code) = UPPER(?)
                """,
                (confirmation_code.strip(),),
            ).fetchone()
        if not row:
            return {"found": False, "error": "No reservation with that code"}
        return {"found": True, "reservation": dict(row)}

    @server.tool(
        name="modify_reservation",
        description=(
            "Change date, time, and/or party_size for an existing reservation. "
            "Provide confirmation_code and any fields to update."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "confirmation_code": {"type": "string"},
                "date": {"type": "string"},
                "time": {"type": "string"},
                "party_size": {"type": "integer"},
            },
            "required": ["confirmation_code"],
        },
    )
    def modify_reservation(
        confirmation_code: str,
        date: str | None = None,
        time: str | None = None,
        party_size: int | None = None,
    ) -> dict[str, Any]:
        current = get_reservation(confirmation_code)
        if not current.get("found"):
            return current
        res = current["reservation"]
        if res["status"] != "confirmed":
            return {"ok": False, "error": f"Cannot modify reservation in status {res['status']}"}

        new_date = date or res["reservation_date"]
        new_time = time or res["reservation_time"]
        new_party = party_size or res["party_size"]

        # Temporarily ignore this booking when checking capacity
        with connect() as conn:
            conn.execute(
                "UPDATE reservations SET status = 'pending_modify' WHERE confirmation_code = ?",
                (res["confirmation_code"],),
            )

        avail = check_availability(res["restaurant_id"], new_date, new_party, preferred_time=new_time)
        if new_time not in avail.get("slots", []):
            with connect() as conn:
                conn.execute(
                    "UPDATE reservations SET status = 'confirmed' WHERE confirmation_code = ?",
                    (res["confirmation_code"],),
                )
            return {
                "ok": False,
                "error": "Requested slot unavailable",
                "alternate_slots": avail.get("slots", [])[:6],
            }

        with connect() as conn:
            conn.execute(
                """
                UPDATE reservations
                SET reservation_date = ?, reservation_time = ?, party_size = ?, status = 'confirmed'
                WHERE confirmation_code = ?
                """,
                (new_date, new_time, new_party, res["confirmation_code"]),
            )
        return {
            "ok": True,
            "confirmation_code": res["confirmation_code"],
            "date": new_date,
            "time": new_time,
            "party_size": new_party,
            "message": "Reservation updated.",
        }

    @server.tool(
        name="cancel_reservation",
        description="Cancel a reservation by confirmation code.",
        input_schema={
            "type": "object",
            "properties": {"confirmation_code": {"type": "string"}},
            "required": ["confirmation_code"],
        },
    )
    def cancel_reservation(confirmation_code: str) -> dict[str, Any]:
        with connect() as conn:
            cur = conn.execute(
                """
                UPDATE reservations SET status = 'cancelled'
                WHERE UPPER(confirmation_code) = UPPER(?) AND status = 'confirmed'
                """,
                (confirmation_code.strip(),),
            )
            if cur.rowcount == 0:
                return {"ok": False, "error": "No active reservation found for that code"}
        return {
            "ok": True,
            "confirmation_code": confirmation_code.upper(),
            "message": "Reservation cancelled. We hope to see you another time.",
        }

    @server.tool(
        name="lookup_policy",
        description=(
            "Look up GoodFoods guest policies: cancellation, max_party, kids, parking, dress_code."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "cancellation | max_party | kids | parking | dress_code",
                }
            },
            "required": ["topic"],
        },
        readOnlyHint=True,
    )
    def lookup_policy(topic: str) -> dict[str, Any]:
        policies = _load_policies()
        key = topic.lower().strip().replace(" ", "_")
        aliases = {
            "cancel": "cancellation",
            "cancellation_policy": "cancellation",
            "party": "max_party",
            "children": "kids",
            "dress": "dress_code",
        }
        key = aliases.get(key, key)
        if key not in policies:
            return {
                "found": False,
                "available_topics": list(policies.keys()),
                "message": "Unknown topic — pick one of the available topics.",
            }
        return {"found": True, "topic": key, "policy": policies[key]}

    @server.tool(
        name="list_areas_and_cuisines",
        description="List distinct areas and cuisines available across GoodFoods locations.",
        input_schema={"type": "object", "properties": {}},
        readOnlyHint=True,
    )
    def list_areas_and_cuisines() -> dict[str, Any]:
        with connect() as conn:
            areas = [r[0] for r in conn.execute("SELECT DISTINCT area FROM restaurants ORDER BY area")]
            cuisines = [r[0] for r in conn.execute("SELECT DISTINCT cuisine FROM restaurants ORDER BY cuisine")]
        return {"areas": areas, "cuisines": cuisines}

    return server
