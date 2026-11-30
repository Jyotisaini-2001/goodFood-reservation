#!/usr/bin/env python3
"""Seed 80 GoodFoods locations + empty reservations table."""

from __future__ import annotations

import json
import random
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "goodfoods.db"

AREAS = [
    "Koramangala", "Indiranagar", "Whitefield", "Jayanagar", "HSR Layout",
    "MG Road", "UB City", "Malleshwaram", "Yelahanka", "Electronic City",
    "BTM Layout", "Sarjapur", "Hebbal", "Banashankari", "Church Street",
]

CUISINES = [
    "Italian", "North Indian", "South Indian", "Chinese", "Japanese",
    "Thai", "Mexican", "Mediterranean", "Continental", "Seafood",
    "Cafe", "BBQ", "Pan-Asian", "Street Food", "Multi-cuisine",
]

AMBIENCES = ["casual", "fine-dining", "family", "romantic", "rooftop", "outdoor", "lively", "quiet"]
PRICE_BANDS = ["₹", "₹₹", "₹₹₹", "₹₹₹₹"]

NAME_PREFIXES = [
    "GoodFoods", "GF Kitchen", "Garden Table", "Spice & Stone", "Olive Grove",
    "Harbor House", "Lotus Leaf", "Ember & Oak", "Blue Platter", "Monsoon Cafe",
]


def _name(i: int, cuisine: str, area: str) -> str:
    prefix = NAME_PREFIXES[i % len(NAME_PREFIXES)]
    if i % 3 == 0:
        return f"{prefix} {area}"
    if i % 3 == 1:
        return f"{prefix} {cuisine}"
    return f"{prefix} #{i:02d}"


def build_restaurants(n: int = 80, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        cuisine = rng.choice(CUISINES)
        area = rng.choice(AREAS)
        capacity = rng.choice([20, 30, 40, 50, 60, 80, 100, 120])
        ambience = rng.choice(AMBIENCES)
        rating = round(rng.uniform(3.6, 4.9), 1)
        price = rng.choice(PRICE_BANDS)
        open_hour = rng.choice([10, 11, 12])
        close_hour = rng.choice([22, 23, 0])
        dietary = rng.sample(
            ["vegetarian-friendly", "vegan-options", "gluten-free", "halal", "jain"],
            k=rng.randint(1, 3),
        )
        rows.append(
            {
                "id": i,
                "name": _name(i, cuisine, area),
                "area": area,
                "cuisine": cuisine,
                "capacity": capacity,
                "ambience": ambience,
                "rating": rating,
                "price_band": price,
                "open_hour": open_hour,
                "close_hour": close_hour if close_hour else 24,
                "dietary_tags": ",".join(dietary),
                "phone": f"+91-80-{4000 + i:04d}{i % 10}",
                "address": f"{rng.randint(1, 200)}, {area} Main Road, Bengaluru",
            }
        )
    return rows


SCHEMA = """
CREATE TABLE IF NOT EXISTS restaurants (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    area TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    capacity INTEGER NOT NULL,
    ambience TEXT NOT NULL,
    rating REAL NOT NULL,
    price_band TEXT NOT NULL,
    open_hour INTEGER NOT NULL,
    close_hour INTEGER NOT NULL,
    dietary_tags TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    confirmation_code TEXT UNIQUE NOT NULL,
    restaurant_id INTEGER NOT NULL,
    guest_name TEXT NOT NULL,
    guest_phone TEXT,
    guest_email TEXT,
    party_size INTEGER NOT NULL,
    reservation_date TEXT NOT NULL,
    reservation_time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
);

CREATE INDEX IF NOT EXISTS idx_res_restaurant_date
    ON reservations(restaurant_id, reservation_date, status);
"""

POLICIES = {
    "cancellation": (
        "Free cancellation up to 2 hours before reservation time. "
        "Late cancellations may affect future priority booking."
    ),
    "max_party": "Parties larger than 12 should call the restaurant directly for private dining.",
    "kids": "Most casual and family locations welcome children; fine-dining prefers 8+.",
    "parking": "Street parking varies by area; Indiranagar and Koramangala locations offer valet on weekends.",
    "dress_code": "Casual smart for most outlets; fine-dining and rooftop prefer smart casual (no shorts).",
}


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    restaurants = build_restaurants(80)
    conn.executemany(
        """
        INSERT INTO restaurants (
            id, name, area, cuisine, capacity, ambience, rating, price_band,
            open_hour, close_hour, dietary_tags, phone, address
        ) VALUES (
            :id, :name, :area, :cuisine, :capacity, :ambience, :rating, :price_band,
            :open_hour, :close_hour, :dietary_tags, :phone, :address
        )
        """,
        restaurants,
    )
    conn.commit()
    conn.close()

    policies_path = ROOT / "data" / "policies.json"
    policies_path.write_text(json.dumps(POLICIES, indent=2), encoding="utf-8")

    catalog_path = ROOT / "data" / "restaurants.json"
    catalog_path.write_text(json.dumps(restaurants, indent=2), encoding="utf-8")

    print(f"Seeded {len(restaurants)} restaurants → {DB_PATH}")
    print(f"Policies → {policies_path}")


if __name__ == "__main__":
    main()
