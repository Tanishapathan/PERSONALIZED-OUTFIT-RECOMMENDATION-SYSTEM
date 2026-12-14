"""SQLite database layer and starter wardrobe data for Atelier AI."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "atelier.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables if needed and seed realistic starter data on first run."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS wardrobe_items (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT NOT NULL DEFAULT '',
                primary_color TEXT NOT NULL,
                color_hex TEXT NOT NULL,
                secondary_color TEXT NOT NULL DEFAULT '',
                fabric TEXT NOT NULL DEFAULT 'cotton',
                pattern TEXT NOT NULL DEFAULT 'solid',
                formality INTEGER NOT NULL DEFAULT 2,
                warmth INTEGER NOT NULL DEFAULT 2,
                weather_tags TEXT NOT NULL DEFAULT '[]',
                occasions TEXT NOT NULL DEFAULT '[]',
                style_tags TEXT NOT NULL DEFAULT '[]',
                brand TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                wear_count INTEGER NOT NULL DEFAULT 0,
                last_worn TEXT,
                clean INTEGER NOT NULL DEFAULT 1,
                favorite INTEGER NOT NULL DEFAULT 0,
                image_data TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                display_name TEXT NOT NULL DEFAULT 'Alex',
                style_profile TEXT NOT NULL DEFAULT 'smart-casual',
                preferred_colors TEXT NOT NULL DEFAULT '[]',
                avoided_colors TEXT NOT NULL DEFAULT '[]',
                fit_preference TEXT NOT NULL DEFAULT 'tailored',
                comfort_priority INTEGER NOT NULL DEFAULT 3,
                default_city TEXT NOT NULL DEFAULT 'New York',
                temperature_unit TEXT NOT NULL DEFAULT 'C',
                custom_rules TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS saved_outfits (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                occasion TEXT NOT NULL,
                weather_condition TEXT NOT NULL,
                temperature_c REAL NOT NULL,
                item_ids TEXT NOT NULL,
                total_score REAL NOT NULL,
                breakdown TEXT NOT NULL DEFAULT '{}',
                reasoning TEXT NOT NULL DEFAULT '',
                warnings TEXT NOT NULL DEFAULT '[]',
                is_favorite INTEGER NOT NULL DEFAULT 0,
                worn_count INTEGER NOT NULL DEFAULT 0,
                last_worn TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_logs (
                id TEXT PRIMARY KEY,
                occasion TEXT NOT NULL,
                weather_condition TEXT NOT NULL,
                temperature_c REAL NOT NULL,
                user_prompt TEXT NOT NULL DEFAULT '',
                trace TEXT NOT NULL,
                top_score REAL,
                candidates_evaluated INTEGER NOT NULL DEFAULT 0,
                revisions INTEGER NOT NULL DEFAULT 0,
                llm_enhanced INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )

        # Ensure default preferences exist
        existing_prefs = conn.execute(
            "SELECT id FROM user_preferences WHERE id = 1"
        ).fetchone()
        if not existing_prefs:
            conn.execute(
                """
                INSERT INTO user_preferences (
                    id, display_name, style_profile, preferred_colors,
                    avoided_colors, fit_preference, comfort_priority,
                    default_city, temperature_unit, custom_rules, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    1,
                    "Alex",
                    "smart-casual",
                    json.dumps(["navy", "ivory", "olive", "charcoal", "camel"]),
                    json.dumps(["neon"]),
                    "tailored",
                    3,
                    "San Francisco",
                    "C",
                    "Prefer breathable natural fabrics when possible and avoid overly stiff outfits for casual days.",
                    _now_iso(),
                ),
            )

        # Seed starter wardrobe if empty
        count = conn.execute("SELECT COUNT(*) AS c FROM wardrobe_items").fetchone()["c"]
        if count == 0:
            _seed_wardrobe(conn)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _days_ago(days: int) -> str:
    return (datetime.now() - timedelta(days=days)).date().isoformat()


def _seed_wardrobe(conn: sqlite3.Connection) -> None:
    now = _now_iso()
    items = [
        # Tops
        {
            "name": "Crisp White Oxford Shirt",
            "category": "top",
            "subcategory": "shirt",
            "primary_color": "white",
            "color_hex": "#F4F2EC",
            "fabric": "cotton",
            "pattern": "solid",
            "formality": 4,
            "warmth": 2,
            "weather_tags": ["sunny", "cloudy", "mild", "windy"],
            "occasions": ["work", "formal", "date", "casual", "travel"],
            "style_tags": ["classic", "smart-casual", "minimalist", "preppy"],
            "brand": "Uniqlo",
            "notes": "Reliable collar, tucks cleanly into chinos or wool trousers.",
            "wear_count": 9,
            "last_worn": _days_ago(6),
            "favorite": 1,
        },
        {
            "name": "Heather Grey Heavyweight Tee",
            "category": "top",
            "subcategory": "t-shirt",
            "primary_color": "grey",
            "color_hex": "#9EA3A8",
            "fabric": "cotton",
            "pattern": "solid",
            "formality": 1,
            "warmth": 1,
            "weather_tags": ["sunny", "hot", "mild", "cloudy"],
            "occasions": ["casual", "travel", "workout"],
            "style_tags": ["minimalist", "streetwear", "sporty"],
            "brand": "COS",
            "notes": "Soft boxy drape, great solo or layered under overshirts.",
            "wear_count": 14,
            "last_worn": _days_ago(2),
            "favorite": 1,
        },
        {
            "name": "Navy Merino Crewneck Sweater",
            "category": "top",
            "subcategory": "sweater",
            "primary_color": "navy",
            "color_hex": "#24344D",
            "fabric": "wool",
            "pattern": "textured",
            "formality": 3,
            "warmth": 4,
            "weather_tags": ["cold", "cloudy", "windy", "mild", "rainy"],
            "occasions": ["work", "casual", "date", "travel"],
            "style_tags": ["classic", "smart-casual", "minimalist"],
            "brand": "Banana Republic",
            "notes": "Fine-gauge merino that layers cleanly under a trench or blazer.",
            "wear_count": 7,
            "last_worn": _days_ago(8),
            "favorite": 0,
        },
        {
            "name": "Sage Linen Button-Down",
            "category": "top",
            "subcategory": "shirt",
            "primary_color": "sage",
            "color_hex": "#8B9E87",
            "fabric": "linen",
            "pattern": "solid",
            "formality": 3,
            "warmth": 1,
            "weather_tags": ["sunny", "hot", "mild"],
            "occasions": ["casual", "date", "travel", "party"],
            "style_tags": ["minimalist", "bohemian", "smart-casual"],
            "brand": "Massimo Dutti",
            "notes": "Airy summer staple; sleeves roll easily.",
            "wear_count": 5,
            "last_worn": _days_ago(11),
            "favorite": 1,
        },
        {
            "name": "Black Ribbed Turtleneck",
            "category": "top",
            "subcategory": "sweater",
            "primary_color": "black",
            "color_hex": "#1F2024",
            "fabric": "wool",
            "pattern": "solid",
            "formality": 4,
            "warmth": 4,
            "weather_tags": ["cold", "cloudy", "windy", "rainy"],
            "occasions": ["date", "party", "formal", "work"],
            "style_tags": ["minimalist", "classic", "smart-casual"],
            "brand": "Everlane",
            "notes": "Sleek evening silhouette with sharp drape.",
            "wear_count": 4,
            "last_worn": _days_ago(14),
            "favorite": 0,
        },
        {
            "name": "Breton Striped Long Sleeve",
            "category": "top",
            "subcategory": "shirt",
            "primary_color": "ivory",
            "color_hex": "#ECE7DC",
            "secondary_color": "navy",
            "fabric": "cotton",
            "pattern": "striped",
            "formality": 2,
            "warmth": 2,
            "weather_tags": ["mild", "cloudy", "windy", "sunny"],
            "occasions": ["casual", "travel", "date"],
            "style_tags": ["classic", "preppy", "smart-casual"],
            "brand": "J.Crew",
            "notes": "Classic navy stripes on off-white cotton jersey.",
            "wear_count": 6,
            "last_worn": _days_ago(9),
            "favorite": 0,
        },
        {
            "name": "Dry-Fit Slate Performance Tee",
            "category": "top",
            "subcategory": "t-shirt",
            "primary_color": "slate",
            "color_hex": "#546A7B",
            "fabric": "technical",
            "pattern": "solid",
            "formality": 1,
            "warmth": 1,
            "weather_tags": ["hot", "sunny", "mild", "cloudy"],
            "occasions": ["workout", "casual", "travel"],
            "style_tags": ["sporty", "minimalist"],
            "brand": "Nike",
            "notes": "Moisture-wicking athletic cut.",
            "wear_count": 10,
            "last_worn": _days_ago(1),
            "clean": 0,
            "favorite": 0,
        },
        # Bottoms
        {
            "name": "Charcoal Tailored Wool Trousers",
            "category": "bottom",
            "subcategory": "trousers",
            "primary_color": "charcoal",
            "color_hex": "#3B3E44",
            "fabric": "wool",
            "pattern": "solid",
            "formality": 4,
            "warmth": 3,
            "weather_tags": ["mild", "cloudy", "cold", "windy", "rainy"],
            "occasions": ["work", "formal", "date", "party"],
            "style_tags": ["classic", "smart-casual", "minimalist"],
            "brand": "Theory",
            "notes": "Single-pleat drape with tapered hem.",
            "wear_count": 8,
            "last_worn": _days_ago(5),
            "favorite": 1,
        },
        {
            "name": "Olive Tapered Chinos",
            "category": "bottom",
            "subcategory": "chinos",
            "primary_color": "olive",
            "color_hex": "#5E6B4F",
            "fabric": "cotton",
            "pattern": "solid",
            "formality": 3,
            "warmth": 2,
            "weather_tags": ["sunny", "mild", "cloudy", "windy"],
            "occasions": ["casual", "work", "date", "travel"],
            "style_tags": ["smart-casual", "classic", "minimalist"],
            "brand": "Bonobos",
            "notes": "Versatile midweight twill.",
            "wear_count": 11,
            "last_worn": _days_ago(4),
            "favorite": 1,
        },
        {
            "name": "Indigo Straight Selvedge Jeans",
            "category": "bottom",
            "subcategory": "jeans",
            "primary_color": "indigo",
            "color_hex": "#2A3F5F",
            "fabric": "denim",
            "pattern": "solid",
            "formality": 2,
            "warmth": 3,
            "weather_tags": ["mild", "cloudy", "cold", "windy", "sunny"],
            "occasions": ["casual", "date", "travel", "party"],
            "style_tags": ["classic", "streetwear", "smart-casual"],
            "brand": "Levi's",
            "notes": "Dark clean wash dresses up easily with loafers.",
            "wear_count": 13,
            "last_worn": _days_ago(3),
            "favorite": 0,
        },
        {
            "name": "Sand Pleated Linen Trousers",
            "category": "bottom",
            "subcategory": "trousers",
            "primary_color": "sand",
            "color_hex": "#CFC2AC",
            "fabric": "linen",
            "pattern": "solid",
            "formality": 3,
            "warmth": 1,
            "weather_tags": ["sunny", "hot", "mild"],
            "occasions": ["casual", "date", "travel", "party"],
            "style_tags": ["minimalist", "bohemian", "smart-casual"],
            "brand": "Arket",
            "notes": "Relaxed breezy fit for warm afternoons.",
            "wear_count": 3,
            "last_worn": _days_ago(16),
            "favorite": 0,
        },
        {
            "name": "Black Tech Joggers",
            "category": "bottom",
            "subcategory": "joggers",
            "primary_color": "black",
            "color_hex": "#222428",
            "fabric": "technical",
            "pattern": "solid",
            "formality": 1,
            "warmth": 2,
            "weather_tags": ["mild", "cloudy", "windy", "cold", "sunny"],
            "occasions": ["workout", "casual", "travel"],
            "style_tags": ["sporty", "streetwear"],
            "brand": "Lululemon",
            "notes": "Four-way stretch, zippered pockets.",
            "wear_count": 9,
            "last_worn": _days_ago(3),
            "favorite": 0,
        },
        # Outerwear
        {
            "name": "Camel Structured Overcoat",
            "category": "outerwear",
            "subcategory": "coat",
            "primary_color": "camel",
            "color_hex": "#B58D63",
            "fabric": "wool",
            "pattern": "solid",
            "formality": 5,
            "warmth": 5,
            "weather_tags": ["cold", "windy", "cloudy"],
            "occasions": ["formal", "work", "date", "party"],
            "style_tags": ["classic", "minimalist", "smart-casual"],
            "brand": "Mango",
            "notes": "Instant polish over knitwear or tailoring.",
            "wear_count": 5,
            "last_worn": _days_ago(10),
            "favorite": 1,
        },
        {
            "name": "Navy Unstructured Blazer",
            "category": "outerwear",
            "subcategory": "blazer",
            "primary_color": "navy",
            "color_hex": "#1E2D44",
            "fabric": "wool",
            "pattern": "textured",
            "formality": 4,
            "warmth": 3,
            "weather_tags": ["mild", "cloudy", "windy", "cold"],
            "occasions": ["work", "formal", "date", "party"],
            "style_tags": ["classic", "smart-casual", "preppy"],
            "brand": "SuitSupply",
            "notes": "Soft shoulder drapes naturally with tees or oxfords.",
            "wear_count": 6,
            "last_worn": _days_ago(7),
            "favorite": 1,
        },
        {
            "name": "Stone Water-Resistant Trench",
            "category": "outerwear",
            "subcategory": "trench",
            "primary_color": "stone",
            "color_hex": "#B8B0A0",
            "fabric": "technical",
            "pattern": "solid",
            "formality": 3,
            "warmth": 3,
            "weather_tags": ["rainy", "windy", "cloudy", "mild", "cold"],
            "occasions": ["work", "casual", "travel", "date", "formal"],
            "style_tags": ["classic", "minimalist", "smart-casual"],
            "brand": "Rains",
            "notes": "Fully windproof and rain-ready without bulk.",
            "wear_count": 4,
            "last_worn": _days_ago(12),
            "favorite": 0,
        },
        {
            "name": "Olive Utility Overshirt",
            "category": "outerwear",
            "subcategory": "jacket",
            "primary_color": "olive",
            "color_hex": "#4E5B43",
            "fabric": "cotton",
            "pattern": "solid",
            "formality": 2,
            "warmth": 2,
            "weather_tags": ["mild", "cloudy", "windy", "sunny"],
            "occasions": ["casual", "travel", "date"],
            "style_tags": ["streetwear", "smart-casual", "minimalist"],
            "brand": "A.P.C.",
            "notes": "Great transitional layer over tees.",
            "wear_count": 7,
            "last_worn": _days_ago(6),
            "favorite": 0,
        },
        # Footwear
        {
            "name": "Minimalist White Leather Sneakers",
            "category": "footwear",
            "subcategory": "sneakers",
            "primary_color": "white",
            "color_hex": "#F1EFEA",
            "fabric": "leather",
            "pattern": "solid",
            "formality": 2,
            "warmth": 2,
            "weather_tags": ["sunny", "mild", "cloudy", "hot", "windy"],
            "occasions": ["casual", "travel", "work", "date", "party"],
            "style_tags": ["minimalist", "smart-casual", "streetwear"],
            "brand": "Common Projects",
            "notes": "Clean low-profile sneaker pairs with nearly anything.",
            "wear_count": 18,
            "last_worn": _days_ago(2),
            "favorite": 1,
        },
        {
            "name": "Dark Brown Chelsea Boots",
            "category": "footwear",
            "subcategory": "boots",
            "primary_color": "brown",
            "color_hex": "#5C3D2E",
            "fabric": "leather",
            "pattern": "solid",
            "formality": 4,
            "warmth": 4,
            "weather_tags": ["cold", "rainy", "windy", "cloudy", "mild"],
            "occasions": ["work", "date", "formal", "party", "casual"],
            "style_tags": ["classic", "smart-casual", "minimalist"],
            "brand": "R.M. Williams",
            "notes": "Weather-treated leather handles wet commutes well.",
            "wear_count": 9,
            "last_worn": _days_ago(5),
            "favorite": 1,
        },
        {
            "name": "Black Leather Penny Loafers",
            "category": "footwear",
            "subcategory": "loafers",
            "primary_color": "black",
            "color_hex": "#1B1C1E",
            "fabric": "leather",
            "pattern": "solid",
            "formality": 5,
            "warmth": 2,
            "weather_tags": ["sunny", "mild", "cloudy", "hot"],
            "occasions": ["formal", "work", "date", "party"],
            "style_tags": ["classic", "preppy", "minimalist"],
            "brand": "G.H. Bass",
            "notes": "Sharp dress silhouette; avoid heavy rain.",
            "wear_count": 5,
            "last_worn": _days_ago(13),
            "favorite": 0,
        },
        {
            "name": "Cloud Running Sneakers",
            "category": "footwear",
            "subcategory": "athletic",
            "primary_color": "grey",
            "color_hex": "#7D848B",
            "fabric": "technical",
            "pattern": "solid",
            "formality": 1,
            "warmth": 1,
            "weather_tags": ["sunny", "hot", "mild", "cloudy"],
            "occasions": ["workout", "casual", "travel"],
            "style_tags": ["sporty"],
            "brand": "On",
            "notes": "Cushioned everyday trainer.",
            "wear_count": 12,
            "last_worn": _days_ago(2),
            "favorite": 0,
        },
        # Accessories
        {
            "name": "Burgundy Woven Leather Belt",
            "category": "accessory",
            "subcategory": "belt",
            "primary_color": "burgundy",
            "color_hex": "#6E2C36",
            "fabric": "leather",
            "pattern": "textured",
            "formality": 3,
            "warmth": 1,
            "weather_tags": ["sunny", "cloudy", "rainy", "cold", "windy", "hot", "mild"],
            "occasions": ["work", "formal", "date", "casual", "party"],
            "style_tags": ["classic", "smart-casual", "preppy"],
            "brand": "Anderson's",
            "notes": "Subtle rich accent that bridges brown and black.",
            "wear_count": 7,
            "last_worn": _days_ago(6),
            "favorite": 0,
        },
        {
            "name": "Silver Minimalist Watch",
            "category": "accessory",
            "subcategory": "watch",
            "primary_color": "silver",
            "color_hex": "#C2C7CC",
            "fabric": "metal",
            "pattern": "solid",
            "formality": 4,
            "warmth": 1,
            "weather_tags": ["sunny", "cloudy", "rainy", "cold", "windy", "hot", "mild"],
            "occasions": ["work", "formal", "date", "party", "casual", "travel"],
            "style_tags": ["minimalist", "classic", "smart-casual"],
            "brand": "Seiko",
            "notes": "Clean dial elevates both tailoring and knitwear.",
            "wear_count": 15,
            "last_worn": _days_ago(1),
            "favorite": 1,
        },
        {
            "name": "Oatmeal Cashmere Scarf",
            "category": "accessory",
            "subcategory": "scarf",
            "primary_color": "ivory",
            "color_hex": "#DFD5C5",
            "fabric": "wool",
            "pattern": "solid",
            "formality": 3,
            "warmth": 5,
            "weather_tags": ["cold", "windy", "rainy"],
            "occasions": ["casual", "work", "formal", "date", "travel"],
            "style_tags": ["classic", "minimalist", "smart-casual"],
            "brand": "Johnstons",
            "notes": "Soft insulating layer for chilly mornings.",
            "wear_count": 3,
            "last_worn": _days_ago(18),
            "favorite": 0,
        },
        {
            "name": "Tortoise Polarized Sunglasses",
            "category": "accessory",
            "subcategory": "sunglasses",
            "primary_color": "brown",
            "color_hex": "#6B4A33",
            "fabric": "acetate",
            "pattern": "textured",
            "formality": 2,
            "warmth": 1,
            "weather_tags": ["sunny", "hot"],
            "occasions": ["casual", "travel", "date", "party"],
            "style_tags": ["classic", "smart-casual", "minimalist"],
            "brand": "Persol",
            "notes": "Warm frame tone suits earth neutrals and navy.",
            "wear_count": 8,
            "last_worn": _days_ago(5),
            "favorite": 0,
        },
    ]

    for item in items:
        conn.execute(
            """
            INSERT INTO wardrobe_items (
                id, name, category, subcategory, primary_color, color_hex,
                secondary_color, fabric, pattern, formality, warmth,
                weather_tags, occasions, style_tags, brand, notes,
                wear_count, last_worn, clean, favorite, image_data, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4())[:8],
                item["name"],
                item["category"],
                item.get("subcategory", ""),
                item["primary_color"],
                item["color_hex"],
                item.get("secondary_color", ""),
                item.get("fabric", "cotton"),
                item.get("pattern", "solid"),
                item.get("formality", 2),
                item.get("warmth", 2),
                json.dumps(item.get("weather_tags", [])),
                json.dumps(item.get("occasions", [])),
                json.dumps(item.get("style_tags", [])),
                item.get("brand", ""),
                item.get("notes", ""),
                item.get("wear_count", 0),
                item.get("last_worn"),
                item.get("clean", 1),
                item.get("favorite", 0),
                item.get("image_data", ""),
                now,
            ),
        )


def _row_to_item(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "subcategory": row["subcategory"],
        "primary_color": row["primary_color"],
        "color_hex": row["color_hex"],
        "secondary_color": row["secondary_color"],
        "fabric": row["fabric"],
        "pattern": row["pattern"],
        "formality": row["formality"],
        "warmth": row["warmth"],
        "weather_tags": json.loads(row["weather_tags"] or "[]"),
        "occasions": json.loads(row["occasions"] or "[]"),
        "style_tags": json.loads(row["style_tags"] or "[]"),
        "brand": row["brand"],
        "notes": row["notes"],
        "wear_count": row["wear_count"],
        "last_worn": row["last_worn"],
        "clean": bool(row["clean"]),
        "favorite": bool(row["favorite"]),
        "image_data": row["image_data"],
        "created_at": row["created_at"],
    }


def list_items() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM wardrobe_items ORDER BY favorite DESC, created_at DESC, name ASC"
        ).fetchall()
    return [_row_to_item(r) for r in rows]


def get_item(item_id: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM wardrobe_items WHERE id = ?", (item_id,)
        ).fetchone()
    return _row_to_item(row) if row else None


def create_item(data: dict[str, Any]) -> dict[str, Any]:
    item_id = str(uuid.uuid4())[:8]
    now = _now_iso()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO wardrobe_items (
                id, name, category, subcategory, primary_color, color_hex,
                secondary_color, fabric, pattern, formality, warmth,
                weather_tags, occasions, style_tags, brand, notes,
                wear_count, last_worn, clean, favorite, image_data, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item_id,
                str(data.get("name", "Untitled Item")).strip()[:100],
                str(data.get("category", "top")).lower(),
                str(data.get("subcategory", "")).lower(),
                str(data.get("primary_color", "black")).lower(),
                str(data.get("color_hex", "#222222")),
                str(data.get("secondary_color", "")).lower(),
                str(data.get("fabric", "cotton")).lower(),
                str(data.get("pattern", "solid")).lower(),
                max(1, min(5, int(data.get("formality", 2)))),
                max(1, min(5, int(data.get("warmth", 2)))),
                json.dumps(list(data.get("weather_tags", []))),
                json.dumps(list(data.get("occasions", []))),
                json.dumps(list(data.get("style_tags", []))),
                str(data.get("brand", "")).strip(),
                str(data.get("notes", "")).strip(),
                int(data.get("wear_count", 0)),
                data.get("last_worn"),
                1 if data.get("clean", True) else 0,
                1 if data.get("favorite", False) else 0,
                str(data.get("image_data", "")),
                now,
            ),
        )
    return get_item(item_id)  # type: ignore[return-value]


def update_item(item_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
    existing = get_item(item_id)
    if not existing:
        return None
    merged = {**existing, **data}
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE wardrobe_items SET
                name = ?, category = ?, subcategory = ?, primary_color = ?,
                color_hex = ?, secondary_color = ?, fabric = ?, pattern = ?,
                formality = ?, warmth = ?, weather_tags = ?, occasions = ?,
                style_tags = ?, brand = ?, notes = ?, wear_count = ?,
                last_worn = ?, clean = ?, favorite = ?, image_data = ?
            WHERE id = ?
            """,
            (
                str(merged["name"]).strip()[:100],
                str(merged["category"]).lower(),
                str(merged.get("subcategory", "")).lower(),
                str(merged["primary_color"]).lower(),
                str(merged["color_hex"]),
                str(merged.get("secondary_color", "")).lower(),
                str(merged.get("fabric", "cotton")).lower(),
                str(merged.get("pattern", "solid")).lower(),
                max(1, min(5, int(merged["formality"]))),
                max(1, min(5, int(merged["warmth"]))),
                json.dumps(list(merged.get("weather_tags", []))),
                json.dumps(list(merged.get("occasions", []))),
                json.dumps(list(merged.get("style_tags", []))),
                str(merged.get("brand", "")).strip(),
                str(merged.get("notes", "")).strip(),
                int(merged.get("wear_count", 0)),
                merged.get("last_worn"),
                1 if merged.get("clean", True) else 0,
                1 if merged.get("favorite", False) else 0,
                str(merged.get("image_data", "")),
                item_id,
            ),
        )
    return get_item(item_id)


def delete_item(item_id: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM wardrobe_items WHERE id = ?", (item_id,))
    return cur.rowcount > 0


def mark_items_worn(item_ids: list[str]) -> int:
    today = datetime.now().date().isoformat()
    with get_connection() as conn:
        updated = 0
        for iid in item_ids:
            cur = conn.execute(
                """
                UPDATE wardrobe_items
                SET wear_count = wear_count + 1, last_worn = ?
                WHERE id = ?
                """,
                (today, iid),
            )
            updated += cur.rowcount
    return updated


def get_preferences() -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM user_preferences WHERE id = 1"
        ).fetchone()
    if not row:
        init_db()
        return get_preferences()
    return {
        "display_name": row["display_name"],
        "style_profile": row["style_profile"],
        "preferred_colors": json.loads(row["preferred_colors"] or "[]"),
        "avoided_colors": json.loads(row["avoided_colors"] or "[]"),
        "fit_preference": row["fit_preference"],
        "comfort_priority": row["comfort_priority"],
        "default_city": row["default_city"],
        "temperature_unit": row["temperature_unit"],
        "custom_rules": row["custom_rules"],
        "updated_at": row["updated_at"],
    }


def update_preferences(data: dict[str, Any]) -> dict[str, Any]:
    current = get_preferences()
    merged = {**current, **data}
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE user_preferences SET
                display_name = ?, style_profile = ?, preferred_colors = ?,
                avoided_colors = ?, fit_preference = ?, comfort_priority = ?,
                default_city = ?, temperature_unit = ?, custom_rules = ?,
                updated_at = ?
            WHERE id = 1
            """,
            (
                str(merged.get("display_name", "Alex")).strip()[:60],
                str(merged.get("style_profile", "smart-casual")).lower(),
                json.dumps(list(merged.get("preferred_colors", []))),
                json.dumps(list(merged.get("avoided_colors", []))),
                str(merged.get("fit_preference", "tailored")).lower(),
                max(1, min(5, int(merged.get("comfort_priority", 3)))),
                str(merged.get("default_city", "San Francisco")).strip()[:80],
                "F" if str(merged.get("temperature_unit", "C")).upper() == "F" else "C",
                str(merged.get("custom_rules", "")).strip()[:500],
                _now_iso(),
            ),
        )
    return get_preferences()


def save_outfit(data: dict[str, Any]) -> dict[str, Any]:
    outfit_id = str(uuid.uuid4())[:8]
    now = _now_iso()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO saved_outfits (
                id, name, occasion, weather_condition, temperature_c,
                item_ids, total_score, breakdown, reasoning, warnings,
                is_favorite, worn_count, last_worn, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                outfit_id,
                str(data.get("name", "Curated Outfit")).strip()[:100],
                str(data.get("occasion", "casual")).lower(),
                str(data.get("weather_condition", "mild")).lower(),
                float(data.get("temperature_c", 20)),
                json.dumps(list(data.get("item_ids", []))),
                float(data.get("total_score", 0)),
                json.dumps(dict(data.get("breakdown", {}))),
                str(data.get("reasoning", "")),
                json.dumps(list(data.get("warnings", []))),
                1 if data.get("is_favorite", False) else 0,
                int(data.get("worn_count", 0)),
                data.get("last_worn"),
                now,
            ),
        )
    return get_saved_outfit(outfit_id)  # type: ignore[return-value]


def get_saved_outfit(outfit_id: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM saved_outfits WHERE id = ?", (outfit_id,)
        ).fetchone()
    if not row:
        return None
    items_map = {it["id"]: it for it in list_items()}
    return _row_to_outfit(row, items_map)


def _row_to_outfit(row: sqlite3.Row, items_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ids = json.loads(row["item_ids"] or "[]")
    return {
        "id": row["id"],
        "name": row["name"],
        "occasion": row["occasion"],
        "weather_condition": row["weather_condition"],
        "temperature_c": row["temperature_c"],
        "item_ids": ids,
        "items": [items_map[i] for i in ids if i in items_map],
        "total_score": row["total_score"],
        "breakdown": json.loads(row["breakdown"] or "{}"),
        "reasoning": row["reasoning"],
        "warnings": json.loads(row["warnings"] or "[]"),
        "is_favorite": bool(row["is_favorite"]),
        "worn_count": row["worn_count"],
        "last_worn": row["last_worn"],
        "created_at": row["created_at"],
    }


def list_saved_outfits() -> list[dict[str, Any]]:
    items_map = {it["id"]: it for it in list_items()}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM saved_outfits ORDER BY is_favorite DESC, created_at DESC"
        ).fetchall()
    return [_row_to_outfit(r, items_map) for r in rows]


def toggle_outfit_favorite(outfit_id: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT is_favorite FROM saved_outfits WHERE id = ?", (outfit_id,)
        ).fetchone()
        if not row:
            return None
        new_val = 0 if row["is_favorite"] else 1
        conn.execute(
            "UPDATE saved_outfits SET is_favorite = ? WHERE id = ?",
            (new_val, outfit_id),
        )
    return get_saved_outfit(outfit_id)


def mark_outfit_worn(outfit_id: str) -> dict[str, Any] | None:
    outfit = get_saved_outfit(outfit_id)
    if not outfit:
        return None
    today = datetime.now().date().isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE saved_outfits
            SET worn_count = worn_count + 1, last_worn = ?
            WHERE id = ?
            """,
            (today, outfit_id),
        )
    mark_items_worn(outfit["item_ids"])
    return get_saved_outfit(outfit_id)


def delete_saved_outfit(outfit_id: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM saved_outfits WHERE id = ?", (outfit_id,))
    return cur.rowcount > 0


def log_agent_run(data: dict[str, Any]) -> dict[str, Any]:
    log_id = str(uuid.uuid4())[:8]
    now = _now_iso()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO agent_logs (
                id, occasion, weather_condition, temperature_c,
                user_prompt, trace, top_score, candidates_evaluated,
                revisions, llm_enhanced, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                log_id,
                str(data.get("occasion", "casual")),
                str(data.get("weather_condition", "mild")),
                float(data.get("temperature_c", 20)),
                str(data.get("user_prompt", "")),
                json.dumps(list(data.get("trace", []))),
                data.get("top_score"),
                int(data.get("candidates_evaluated", 0)),
                int(data.get("revisions", 0)),
                1 if data.get("llm_enhanced", False) else 0,
                now,
            ),
        )
    return {"id": log_id, "created_at": now}


def list_agent_logs(limit: int = 20) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM agent_logs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [
        {
            "id": r["id"],
            "occasion": r["occasion"],
            "weather_condition": r["weather_condition"],
            "temperature_c": r["temperature_c"],
            "user_prompt": r["user_prompt"],
            "trace": json.loads(r["trace"] or "[]"),
            "top_score": r["top_score"],
            "candidates_evaluated": r["candidates_evaluated"],
            "revisions": r["revisions"],
            "llm_enhanced": bool(r["llm_enhanced"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]
