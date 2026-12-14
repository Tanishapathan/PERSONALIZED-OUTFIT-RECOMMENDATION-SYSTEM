"""Specialized AI Agent Engine for Atelier AI.

Implements three cooperating agents orchestrated by OutfitCoordinator:
  1. WardrobeAgent     - manages inventory, freshness rotation, gap analysis & NL parsing
  2. PlannerAgent      - composes harmonious outfits using color theory, occasion & prompt intent
  3. SuitabilityAgent  - audits outfits across 5 suitability axes and triggers revision loops

Runs 100% locally with deterministic domain intelligence, and optionally enriches
reasoning with Gemini or OpenAI when GEMINI_API_KEY / OPENAI_API_KEY is configured.
"""

from __future__ import annotations

import colorsys
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from itertools import product
from typing import Any

# ---------------------------------------------------------------------------
# Color & Fashion Knowledge Tables
# ---------------------------------------------------------------------------

NEUTRAL_COLORS = {
    "white", "ivory", "cream", "off-white", "black", "charcoal", "grey", "gray",
    "slate", "navy", "indigo", "beige", "sand", "stone", "tan", "khaki", "camel",
    "brown", "taupe", "silver", "oatmeal", "olive",
}

COLOR_HEX_MAP = {
    "black": "#1F2024",
    "white": "#F4F2EC",
    "ivory": "#ECE7DC",
    "cream": "#F0E9D8",
    "grey": "#8F9499",
    "gray": "#8F9499",
    "charcoal": "#3B3E44",
    "slate": "#546A7B",
    "navy": "#24344D",
    "indigo": "#2A3F5F",
    "blue": "#3B6FA0",
    "sky": "#89B4D4",
    "olive": "#5E6B4F",
    "sage": "#8B9E87",
    "green": "#3F6D4E",
    "emerald": "#28664A",
    "beige": "#D6C7B2",
    "sand": "#CFC2AC",
    "stone": "#B8B0A0",
    "camel": "#B58D63",
    "tan": "#C49A6C",
    "brown": "#5C3D2E",
    "burgundy": "#6E2C36",
    "maroon": "#662830",
    "red": "#A63232",
    "rust": "#9F4D32",
    "terracotta": "#B55D43",
    "orange": "#C86D3B",
    "mustard": "#C49635",
    "yellow": "#D9B94E",
    "pink": "#D49AA6",
    "blush": "#DFB8BE",
    "lavender": "#A399C0",
    "purple": "#5F4B7A",
    "silver": "#C2C7CC",
    "gold": "#C5A059",
    "neon": "#C8FF00",
}

OCCASION_FORMALITY_TARGET = {
    "workout": (1, 1),
    "casual": (1, 3),
    "travel": (1, 3),
    "work": (3, 4),
    "date": (3, 4),
    "party": (3, 5),
    "formal": (4, 5),
}

OCCASION_LABELS = {
    "casual": "Casual",
    "work": "Work / Office",
    "formal": "Formal Event",
    "date": "Date Night",
    "party": "Evening / Party",
    "workout": "Workout / Active",
    "travel": "Travel",
}

BREATHABLE_FABRICS = {"linen", "cotton", "bamboo", "silk", "technical"}
WARM_FABRICS = {"wool", "cashmere", "fleece", "corduroy", "suede", "leather", "denim"}
RAIN_FRIENDLY_FABRICS = {"technical", "leather", "nylon", "polyester", "waxed cotton"}
RAIN_RISKY_FABRICS = {"suede", "linen", "silk", "velvet"}


def _hex_to_hsv(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return (0.0, 0.0, 0.5)
    try:
        r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
        return colorsys.rgb_to_hsv(r, g, b)
    except ValueError:
        return (0.0, 0.0, 0.5)


def _days_since(date_str: str | None) -> int:
    if not date_str:
        return 30
    try:
        d = datetime.fromisoformat(date_str[:10]).date()
        return max(0, (date.today() - d).days)
    except ValueError:
        return 14


def _target_warmth(temp_c: float, condition: str) -> float:
    if temp_c <= 5:
        base = 4.6
    elif temp_c <= 11:
        base = 3.9
    elif temp_c <= 17:
        base = 3.0
    elif temp_c <= 22:
        base = 2.3
    elif temp_c <= 27:
        base = 1.6
    else:
        base = 1.1
    if condition in {"windy", "rainy"}:
        base = min(5.0, base + 0.4)
    if condition == "cold":
        base = max(base, 4.0)
    if condition == "hot":
        base = min(base, 1.5)
    return base


def _extract_prompt_signals(prompt: str) -> dict[str, Any]:
    """Extract soft intent signals from natural-language styling request."""
    text = (prompt or "").lower()
    signals: dict[str, Any] = {
        "preferred_colors": [],
        "avoid_colors": [],
        "boost_formality": 0,
        "boost_comfort": False,
        "prefer_layers": False,
        "keywords": [],
    }
    if not text.strip():
        return signals

    for color in COLOR_HEX_MAP:
        if re.search(rf"\b(no|not|avoid|without)\s+{color}\b", text):
            signals["avoid_colors"].append(color)
        elif re.search(rf"\b{color}\b", text):
            signals["preferred_colors"].append(color)

    if any(w in text for w in ["sharp", "polished", "client", "interview", "dressy", "upscale", "elegant", "presentation"]):
        signals["boost_formality"] = 1
    if any(w in text for w in ["relaxed", "chill", "cozy", "easy", "comfy", "comfortable", "laid-back", "weekend"]):
        signals["boost_comfort"] = True
        if signals["boost_formality"] == 0:
            signals["boost_formality"] = -0.5
    if any(w in text for w in ["layer", "layers", "jacket", "coat", "blazer", "breezy"]):
        signals["prefer_layers"] = True

    return signals


def evaluate_color_harmony(items: list[dict[str, Any]]) -> tuple[float, str]:
    """Score color pairing harmony (0-100) and return a short rationale."""
    if not items:
        return 50.0, "Insufficient items to evaluate palette."

    names = [it["primary_color"].lower() for it in items]
    neutrals = [it for it in items if it["primary_color"].lower() in NEUTRAL_COLORS]
    accents = [it for it in items if it["primary_color"].lower() not in NEUTRAL_COLORS]
    neutral_ratio = len(neutrals) / len(items)

    # Check saturation / hue relationships for accents
    accent_hues = []
    for it in accents:
        h, s, v = _hex_to_hsv(it["color_hex"])
        if s > 0.2:
            accent_hues.append((h * 360.0, it["primary_color"]))

    score = 78.0
    notes = []

    if len(set(names)) == 1:
        score = 92.0
        notes.append(f"Cohesive tonal {names[0]} look")
    elif neutral_ratio >= 0.75 and len(accent_hues) <= 1:
        score = 94.0
        if accent_hues:
            notes.append(f"Anchored neutrals with a subtle {accent_hues[0][1]} accent")
        else:
            notes.append("Refined neutral-on-neutral palette")
    elif len(accent_hues) == 2:
        diff = abs(accent_hues[0][0] - accent_hues[1][0])
        diff = min(diff, 360 - diff)
        if diff <= 38:
            score = 89.0
            notes.append(f"Analogous harmony between {accent_hues[0][1]} and {accent_hues[1][1]}")
        elif 150 <= diff <= 205:
            score = 86.0
            notes.append(f"Complementary contrast pairing {accent_hues[0][1]} and {accent_hues[1][1]}")
        else:
            score = 76.0
            notes.append(f"Balanced contrast across {accent_hues[0][1]} and {accent_hues[1][1]}")
    elif len(accent_hues) >= 3:
        score = 62.0
        notes.append("Multiple bold accent colors compete for attention")
    else:
        score = 86.0
        notes.append("Balanced tonal pairing")

    # Pattern check
    bold_patterns = [it for it in items if it.get("pattern") in {"striped", "plaid", "floral", "patterned"}]
    if len(bold_patterns) >= 2:
        score -= 14.0
        notes.append("two statement patterns may visually clash")
    elif len(bold_patterns) == 1:
        score += 2.0
        notes.append(f"single {bold_patterns[0]['pattern']} piece adds subtle interest")

    # Brown + black caution for very formal looks (soft note only)
    color_set = set(names)
    if "navy" in color_set and "black" in color_set and len(items) <= 3:
        score -= 2.0

    return max(35.0, min(100.0, score)), "; ".join(notes).capitalize() + "."


# ---------------------------------------------------------------------------
# Specialized Agent 1: Wardrobe Manager Agent
# ---------------------------------------------------------------------------

class WardrobeAgent:
    """Curates available inventory, computes rotation scores, parses natural language, and detects gaps."""

    name = "Wardrobe Manager Agent"
    role = "Inventory, Laundry & Freshness Specialist"

    def curate_inventory(
        self,
        all_items: list[dict[str, Any]],
        locked_ids: list[str],
        include_laundry: bool = False,
    ) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
        t0 = time.perf_counter()
        locked_set = set(locked_ids)

        available = [
            it for it in all_items
            if it.get("clean", True) or include_laundry or it["id"] in locked_set
        ]
        excluded_dirty = [
            it["name"] for it in all_items
            if not it.get("clean", True) and not include_laundry and it["id"] not in locked_set
        ]

        buckets: dict[str, list[dict[str, Any]]] = {
            "top": [],
            "bottom": [],
            "dress": [],
            "outerwear": [],
            "footwear": [],
            "accessory": [],
        }
        for it in available:
            cat = it.get("category", "top")
            if cat == "one-piece":
                cat = "dress"
            if cat in buckets:
                enriched = dict(it)
                days = _days_since(it.get("last_worn"))
                # Freshness score: items worn 10+ days ago get highest score
                enriched["_days_since_worn"] = days
                enriched["_freshness"] = min(100.0, 52.0 + days * 4.5)
                if days <= 1:
                    enriched["_freshness"] = 45.0
                buckets[cat].append(enriched)

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        summary = f"Cleared {len(available)} of {len(all_items)} items for styling"
        if excluded_dirty:
            summary += f"; held back {len(excluded_dirty)} in laundry ({', '.join(excluded_dirty[:2])})"
        if locked_ids:
            summary += f"; locked {len(locked_ids)} must-include piece(s)"

        trace = {
            "agent": self.name,
            "role": self.role,
            "status": "complete",
            "duration_ms": elapsed_ms,
            "summary": summary + ".",
            "details": {
                "total_items": len(all_items),
                "available_items": len(available),
                "excluded_laundry": len(excluded_dirty),
                "counts_by_category": {k: len(v) for k, v in buckets.items()},
            },
        }
        return buckets, trace

    def analyze_wardrobe(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        """Produce a comprehensive wardrobe health & gap report."""
        counts: dict[str, int] = {
            "top": 0, "bottom": 0, "dress": 0,
            "outerwear": 0, "footwear": 0, "accessory": 0,
        }
        occasion_coverage: dict[str, int] = {k: 0 for k in OCCASION_LABELS}
        weather_coverage: dict[str, int] = {
            "sunny": 0, "cloudy": 0, "rainy": 0, "cold": 0, "windy": 0, "hot": 0, "mild": 0
        }
        color_counts: dict[str, int] = {}

        clean_count = 0
        for it in items:
            cat = "dress" if it.get("category") == "one-piece" else it.get("category", "top")
            counts[cat] = counts.get(cat, 0) + 1
            if it.get("clean", True):
                clean_count += 1
            for occ in it.get("occasions", []):
                if occ in occasion_coverage:
                    occasion_coverage[occ] += 1
            for w in it.get("weather_tags", []):
                if w in weather_coverage:
                    weather_coverage[w] += 1
            c = it.get("primary_color", "other").lower()
            color_counts[c] = color_counts.get(c, 0) + 1

        gaps: list[dict[str, str]] = []
        if counts["top"] < 3:
            gaps.append({"severity": "high", "title": "Low top rotation", "suggestion": "Add 2–3 versatile shirts or knits to increase outfit combinations."})
        if counts["bottom"] < 2:
            gaps.append({"severity": "high", "title": "Limited bottoms", "suggestion": "Add a neutral trouser or dark jean to anchor more looks."})
        if counts["footwear"] < 2:
            gaps.append({"severity": "medium", "title": "Footwear gap", "suggestion": "Having both a casual sneaker and a dress shoe unlocks far more occasions."})
        has_rain_layer = any(
            it.get("category") == "outerwear" and "rainy" in it.get("weather_tags", [])
            for it in items
        )
        if not has_rain_layer:
            gaps.append({"severity": "medium", "title": "No rain-ready outerwear", "suggestion": "Consider adding a water-resistant trench or shell jacket."})
        has_warm_layer = any(
            it.get("category") == "outerwear" and it.get("warmth", 0) >= 4
            for it in items
        )
        if not has_warm_layer:
            gaps.append({"severity": "low", "title": "Missing heavy winter layer", "suggestion": "A wool coat or insulated jacket strengthens cold-weather outfits."})
        if occasion_coverage.get("formal", 0) < 3:
            gaps.append({"severity": "low", "title": "Sparse formal options", "suggestion": "Add structured trousers, blazer, or dress footwear for formal events."})

        underworn = sorted(
            items,
            key=lambda x: (x.get("wear_count", 0), -_days_since(x.get("last_worn"))),
        )[:4]

        most_worn = sorted(items, key=lambda x: -x.get("wear_count", 0))[:4]
        top_colors = sorted(color_counts.items(), key=lambda kv: -kv[1])[:6]

        neutral_count = sum(v for k, v in color_counts.items() if k in NEUTRAL_COLORS)
        neutral_pct = round((neutral_count / len(items) * 100), 1) if items else 0.0

        # Overall health score (0-100)
        health = 50.0
        health += min(20.0, len(items) * 1.1)
        health += 10.0 if counts["outerwear"] >= 2 else 4.0
        health += 10.0 if counts["footwear"] >= 2 else 3.0
        health += 10.0 if has_rain_layer else 0.0
        health -= len([g for g in gaps if g["severity"] == "high"]) * 12.0
        health = max(20.0, min(100.0, round(health)))

        return {
            "total_items": len(items),
            "clean_items": clean_count,
            "laundry_items": len(items) - clean_count,
            "health_score": health,
            "neutral_ratio": neutral_pct,
            "counts_by_category": counts,
            "occasion_coverage": occasion_coverage,
            "weather_coverage": weather_coverage,
            "top_colors": [{"color": k, "count": v, "hex": COLOR_HEX_MAP.get(k, "#888888")} for k, v in top_colors],
            "gaps": gaps,
            "underworn_gems": [{"id": x["id"], "name": x["name"], "category": x["category"], "color_hex": x["color_hex"], "wear_count": x.get("wear_count", 0)} for x in underworn],
            "most_worn": [{"id": x["id"], "name": x["name"], "category": x["category"], "color_hex": x["color_hex"], "wear_count": x.get("wear_count", 0)} for x in most_worn],
        }

    def quick_add_parse(self, text: str) -> dict[str, Any]:
        """Parse natural language garment description into structured attributes."""
        lower = text.lower().strip()

        # Color detection
        primary_color = "black"
        for color in COLOR_HEX_MAP:
            if re.search(rf"\b{color}\b", lower):
                primary_color = color
                break

        # Category & subcategory detection
        category = "top"
        subcategory = "shirt"
        cat_rules = [
            ("outerwear", "coat", ["overcoat", "trench", "parka", "peacoat", "coat"]),
            ("outerwear", "blazer", ["blazer", "suit jacket", "sport coat"]),
            ("outerwear", "jacket", ["jacket", "overshirt", "bomber", "cardigan", "windbreaker", "shell"]),
            ("footwear", "boots", ["boot", "boots", "chelsea"]),
            ("footwear", "loafers", ["loafer", "loafers", "oxford shoe", "derby", "dress shoe"]),
            ("footwear", "sneakers", ["sneaker", "sneakers", "trainer", "running shoe", "runners"]),
            ("footwear", "sandals", ["sandal", "sandals", "heel", "heels", "flat", "flats"]),
            ("bottom", "jeans", ["jeans", "denim pants"]),
            ("bottom", "chinos", ["chino", "chinos", "khaki", "khakis"]),
            ("bottom", "trousers", ["trouser", "trousers", "slacks", "pants"]),
            ("bottom", "joggers", ["jogger", "joggers", "sweatpants", "shorts"]),
            ("bottom", "skirt", ["skirt"]),
            ("dress", "dress", ["dress", "jumpsuit", "romper"]),
            ("accessory", "scarf", ["scarf"]),
            ("accessory", "belt", ["belt"]),
            ("accessory", "watch", ["watch"]),
            ("accessory", "sunglasses", ["sunglasses", "shades"]),
            ("accessory", "bag", ["bag", "tote", "backpack"]),
            ("accessory", "hat", ["hat", "cap", "beanie"]),
            ("top", "sweater", ["sweater", "knit", "pullover", "turtleneck", "hoodie", "crewneck"]),
            ("top", "t-shirt", ["t-shirt", "tee", "tank", "polo"]),
            ("top", "shirt", ["shirt", "blouse", "button-down", "oxford"]),
        ]
        for cat, sub, kws in cat_rules:
            if any(re.search(rf"\b{re.escape(kw)}\b", lower) for kw in kws):
                category = cat
                subcategory = sub
                break

        # Fabric detection
        fabric = "cotton"
        for fab in ["cashmere", "linen", "wool", "silk", "denim", "leather", "suede", "technical", "fleece", "nylon", "cotton"]:
            if re.search(rf"\b{fab}\b", lower):
                fabric = fab
                break

        # Pattern detection
        pattern = "solid"
        for pat in ["striped", "stripe", "plaid", "check", "floral", "textured", "ribbed"]:
            if pat in lower:
                pattern = "striped" if pat == "stripe" else ("plaid" if pat == "check" else ("textured" if pat == "ribbed" else pat))
                break

        # Formality & warmth inference
        formality = 3
        if any(w in lower for w in ["formal", "suit", "blazer", "overcoat", "loafer", "dress", "silk", "tux", "tailored"]):
            formality = 4 if "formal" not in lower else 5
        elif any(w in lower for w in ["casual", "tee", "t-shirt", "hoodie", "jogger", "sneaker", "shorts", "workout", "gym"]):
            formality = 1 if any(w in lower for w in ["workout", "gym", "jogger"]) else 2

        warmth = 2
        if any(w in lower for w in ["winter", "heavy", "wool", "cashmere", "fleece", "overcoat", "parka", "cold", "puffer"]):
            warmth = 4 if "heavy" not in lower else 5
        elif any(w in lower for w in ["summer", "linen", "lightweight", "breezy", "shorts", "tank", "hot", "airy"]):
            warmth = 1
        elif any(w in lower for w in ["autumn", "fall", "spring", "mild", "sweater", "boot", "jacket", "trench"]):
            warmth = 3

        # Occasions
        occasions = []
        for occ in OCCASION_LABELS:
            if occ in lower or (occ == "work" and any(w in lower for w in ["office", "business"])) or (occ == "workout" and any(w in lower for w in ["gym", "run", "athletic"])):
                occasions.append(occ)
        if not occasions:
            if formality >= 4:
                occasions = ["work", "formal", "date"]
            elif formality == 3:
                occasions = ["work", "casual", "date"]
            else:
                occasions = ["casual", "travel"]

        # Weather tags
        weather_tags = []
        if any(w in lower for w in ["rain", "waterproof", "water-resistant", "trench"]):
            weather_tags.extend(["rainy", "windy", "cloudy"])
        if warmth >= 4:
            weather_tags.extend(["cold", "windy", "cloudy"])
        elif warmth == 1:
            weather_tags.extend(["sunny", "hot", "mild"])
        else:
            weather_tags.extend(["mild", "sunny", "cloudy"])
        weather_tags = list(dict.fromkeys(weather_tags))

        # Clean title
        clean_name = text.strip()
        clean_name = re.sub(r"^(add|create|new)\s+(a|an|my)?\s*", "", clean_name, flags=re.IGNORECASE)
        clean_name = re.split(r"\s+(for|in|great for|good for)\s+", clean_name, maxsplit=1, flags=re.IGNORECASE)[0]
        clean_name = " ".join(w.capitalize() for w in clean_name.split())[:60]
        if not clean_name:
            clean_name = f"{primary_color.capitalize()} {subcategory.capitalize()}"

        return {
            "name": clean_name,
            "category": category,
            "subcategory": subcategory,
            "primary_color": primary_color,
            "color_hex": COLOR_HEX_MAP.get(primary_color, "#3B3E44"),
            "fabric": fabric,
            "pattern": pattern,
            "formality": formality,
            "warmth": warmth,
            "weather_tags": weather_tags,
            "occasions": occasions,
            "style_tags": ["smart-casual"] if formality >= 3 else ["minimalist", "casual"],
        }


# ---------------------------------------------------------------------------
# Specialized Agent 2: Outfit Planner Agent
# ---------------------------------------------------------------------------

class PlannerAgent:
    """Builds candidate outfits aligned to occasion, weather, color theory, and preferences."""

    name = "Outfit Planner Agent"
    role = "Color Theory & Silhouette Composer"

    def generate_candidates(
        self,
        buckets: dict[str, list[dict[str, Any]]],
        context: dict[str, Any],
        preferences: dict[str, Any],
        locked_ids: list[str],
        feedback: list[dict[str, str]] | None = None,
        max_candidates: int = 24,
    ) -> tuple[list[list[dict[str, Any]]], dict[str, Any]]:
        t0 = time.perf_counter()
        occasion = context["occasion"]
        temp_c = float(context["temperature_c"])
        condition = context["weather_condition"]
        prompt_signals = _extract_prompt_signals(context.get("user_prompt", ""))
        locked_set = set(locked_ids)

        need_outerwear = temp_c <= 17 or condition in {"cold", "rainy", "windy"} or prompt_signals["prefer_layers"]
        strongly_need_outerwear = temp_c <= 12 or condition in {"cold", "rainy"}

        # Pre-rank items within each bucket for fast, high-quality combination search
        def rank_item(it: dict[str, Any]) -> float:
            s = 0.0
            if it["id"] in locked_set:
                return 1000.0
            if occasion in it.get("occasions", []):
                s += 24.0
            if condition in it.get("weather_tags", []):
                s += 16.0
            t_min, t_max = OCCASION_FORMALITY_TARGET.get(occasion, (2, 3))
            target_f = (t_min + t_max) / 2.0 + prompt_signals["boost_formality"]
            s -= abs(it.get("formality", 2) - target_f) * 5.0
            s -= abs(it.get("warmth", 2) - _target_warmth(temp_c, condition)) * 3.5

            color = it.get("primary_color", "").lower()
            if color in {c.lower() for c in preferences.get("preferred_colors", [])}:
                s += 6.0
            if color in {c.lower() for c in preferences.get("avoided_colors", [])}:
                s -= 18.0
            if color in prompt_signals["preferred_colors"]:
                s += 14.0
            if color in prompt_signals["avoid_colors"]:
                s -= 25.0

            style = preferences.get("style_profile", "smart-casual")
            if style in it.get("style_tags", []):
                s += 7.0
            if it.get("favorite"):
                s += 3.0
            s += (it.get("_freshness", 70.0) - 70.0) * 0.12

            # Revision feedback penalties
            if feedback:
                for fb in feedback:
                    if fb.get("item_id") == it["id"]:
                        s -= 28.0
            return s

        tops = sorted(buckets.get("top", []), key=rank_item, reverse=True)[:5]
        bottoms = sorted(buckets.get("bottom", []), key=rank_item, reverse=True)[:5]
        dresses = sorted(buckets.get("dress", []), key=rank_item, reverse=True)[:3]
        footwear = sorted(buckets.get("footwear", []), key=rank_item, reverse=True)[:4]
        outerwear = sorted(buckets.get("outerwear", []), key=rank_item, reverse=True)[:4]
        accessories = sorted(buckets.get("accessory", []), key=rank_item, reverse=True)[:3]

        # Ensure any locked item is always present in its bucket slice
        for cat, lst in [("top", tops), ("bottom", bottoms), ("dress", dresses),
                         ("footwear", footwear), ("outerwear", outerwear), ("accessory", accessories)]:
            for it in buckets.get(cat, []):
                if it["id"] in locked_set and all(x["id"] != it["id"] for x in lst):
                    lst.insert(0, it)

        locked_cats = {}
        for cat, lst in [("top", tops), ("bottom", bottoms), ("dress", dresses),
                         ("footwear", footwear), ("outerwear", outerwear), ("accessory", accessories)]:
            for it in lst:
                if it["id"] in locked_set:
                    locked_cats.setdefault(cat, []).append(it)

        outer_options: list[dict[str, Any] | None]
        if "outerwear" in locked_cats:
            outer_options = locked_cats["outerwear"]
        elif strongly_need_outerwear and outerwear:
            outer_options = list(outerwear[:3])
        elif need_outerwear and outerwear:
            outer_options = list(outerwear[:2]) + [None]
        else:
            outer_options = [None] + (outerwear[:1] if occasion in {"work", "formal"} and temp_c <= 24 else [])

        candidates: list[list[dict[str, Any]]] = []

        # Base combos: top + bottom + footwear (+ optional outerwear)
        if tops and bottoms and footwear:
            t_pool = locked_cats.get("top", tops)
            b_pool = locked_cats.get("bottom", bottoms)
            f_pool = locked_cats.get("footwear", footwear)
            for t, b, f, o in product(t_pool, b_pool, f_pool, outer_options):
                combo = [t, b] + ([o] if o else []) + [f]
                candidates.append(combo)

        # Dress / one-piece combos
        if dresses and footwear and "top" not in locked_cats and "bottom" not in locked_cats:
            d_pool = locked_cats.get("dress", dresses)
            f_pool = locked_cats.get("footwear", footwear)
            for d, f, o in product(d_pool, f_pool, outer_options):
                combo = [d] + ([o] if o else []) + [f]
                candidates.append(combo)

        # Add best matching accessory (or locked accessory)
        if accessories:
            enriched_candidates = []
            for combo in candidates:
                if "accessory" in locked_cats:
                    combo = combo + locked_cats["accessory"][:2]
                else:
                    # Pick best weather-matching accessory (e.g., scarf in cold, sunglasses in sunny)
                    best_acc = None
                    for acc in accessories:
                        sub = acc.get("subcategory", "")
                        if sub == "scarf" and temp_c > 16:
                            continue
                        if sub == "sunglasses" and condition not in {"sunny", "hot"}:
                            continue
                        if occasion == "workout" and sub in {"belt", "scarf", "watch"}:
                            continue
                        best_acc = acc
                        break
                    if best_acc:
                        combo = combo + [best_acc]
                enriched_candidates.append(combo)
            candidates = enriched_candidates

        # Filter to ensure all locked IDs are included
        if locked_set:
            filtered = [c for c in candidates if locked_set.issubset({it["id"] for it in c})]
            if filtered:
                candidates = filtered

        # Deduplicate and cap
        seen = set()
        unique_candidates = []
        for combo in candidates:
            key = tuple(sorted(it["id"] for it in combo))
            if key not in seen:
                seen.add(key)
                unique_candidates.append(combo)

        # Quick heuristic pre-sort so top candidates represent diversity
        def quick_combo_score(combo: list[dict[str, Any]]) -> float:
            h_score, _ = evaluate_color_harmony(combo)
            return sum(rank_item(it) for it in combo) / max(1, len(combo)) + h_score * 0.25

        unique_candidates.sort(key=quick_combo_score, reverse=True)
        selected = unique_candidates[:max_candidates]

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        rev_note = " (revision pass applying critic feedback)" if feedback else ""
        summary = (
            f"Composed {len(selected)} candidate outfits{rev_note} for "
            f"{OCCASION_LABELS.get(occasion, occasion)} at {round(temp_c)}°C ({condition})"
        )
        if need_outerwear:
            summary += " with layering prioritized"

        trace = {
            "agent": self.name,
            "role": self.role,
            "status": "complete",
            "duration_ms": elapsed_ms,
            "summary": summary + ".",
            "details": {
                "candidates_generated": len(unique_candidates),
                "candidates_sent_to_critic": len(selected),
                "layering_recommended": need_outerwear,
                "prompt_signals": prompt_signals,
                "revision_pass": bool(feedback),
            },
        }
        return selected, trace


# ---------------------------------------------------------------------------
# Specialized Agent 3: Suitability Critic Agent
# ---------------------------------------------------------------------------

class SuitabilityAgent:
    """Independently audits outfits across 5 suitability dimensions and flags conflicts."""

    name = "Suitability Critic Agent"
    role = "Weather, Dress-Code & Harmony Auditor"

    def evaluate_all(
        self,
        candidates: list[list[dict[str, Any]]],
        context: dict[str, Any],
        preferences: dict[str, Any],
        all_available: dict[str, list[dict[str, Any]]],
    ) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, str]]]:
        t0 = time.perf_counter()
        evaluated = [
            self._audit_outfit(combo, context, preferences, all_available)
            for combo in candidates
        ]
        evaluated.sort(key=lambda r: r["total_score"], reverse=True)

        # Diversify top 3 so they don't all look nearly identical
        top_results = self._pick_diverse_top(evaluated, k=3)
        top_score = top_results[0]["total_score"] if top_results else 0.0

        # Gather feedback items if top recommendations have fixable conflicts
        feedback: list[dict[str, str]] = []
        if top_results:
            best = top_results[0]
            if best["total_score"] < 80 or best["critical_conflicts"]:
                for cf in best["critical_conflicts"]:
                    feedback.append(cf)

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        warnings_count = sum(len(r["warnings"]) for r in top_results)
        verdict = "Approved" if not feedback else "Flagged for revision"

        trace = {
            "agent": self.name,
            "role": self.role,
            "status": "warning" if feedback else "complete",
            "duration_ms": elapsed_ms,
            "summary": (
                f"Audited {len(evaluated)} outfits across 5 dimensions. "
                f"Top score: {top_score}/100 ({verdict}); {warnings_count} styling note(s) attached."
            ),
            "details": {
                "evaluated": len(evaluated),
                "top_score": top_score,
                "verdict": verdict,
                "conflicts_found": len(feedback),
            },
        }
        return top_results, trace, feedback

    def _audit_outfit(
        self,
        combo: list[dict[str, Any]],
        context: dict[str, Any],
        preferences: dict[str, Any],
        all_available: dict[str, list[dict[str, Any]]],
    ) -> dict[str, Any]:
        occasion = context["occasion"]
        temp_c = float(context["temperature_c"])
        condition = context["weather_condition"]
        prompt_signals = _extract_prompt_signals(context.get("user_prompt", ""))

        warnings: list[str] = []
        critical_conflicts: list[dict[str, str]] = []

        # 1. Weather Readiness (0-100)
        target_w = _target_warmth(temp_c, condition)
        core_items = [it for it in combo if it.get("category") != "accessory"]
        avg_warmth = sum(it.get("warmth", 2) for it in core_items) / max(1, len(core_items))
        warmth_diff = abs(avg_warmth - target_w)
        weather_score = max(35.0, 98.0 - warmth_diff * 18.0)

        has_outerwear = any(it.get("category") == "outerwear" for it in combo)
        has_rain_shell = any(
            it.get("category") == "outerwear" and "rainy" in it.get("weather_tags", [])
            for it in combo
        )

        if temp_c <= 11 and not has_outerwear:
            weather_score -= 18.0
            warnings.append(f"Consider adding a warm outer layer for {round(temp_c)}°C weather.")
        if condition == "rainy" and not has_rain_shell:
            weather_score -= 12.0
            warnings.append("No water-resistant outerwear included for rainy conditions.")

        for it in combo:
            fab = it.get("fabric", "").lower()
            if condition == "rainy" and fab in RAIN_RISKY_FABRICS:
                weather_score -= 14.0
                warnings.append(f"{it['name']} ({fab}) is sensitive to rain.")
                critical_conflicts.append({"item_id": it["id"], "reason": f"{fab} risky in rain"})
            if temp_c >= 27 and it.get("warmth", 2) >= 4 and it.get("category") != "accessory":
                weather_score -= 16.0
                warnings.append(f"{it['name']} may feel too warm at {round(temp_c)}°C.")
                critical_conflicts.append({"item_id": it["id"], "reason": "too warm for temperature"})
            if condition == "rainy" and it.get("subcategory") == "loafers":
                weather_score -= 8.0
                warnings.append(f"{it['name']} have smooth leather soles—tread carefully in rain.")

        weather_score = max(25.0, min(100.0, round(weather_score, 1)))

        # 2. Occasion Appropriateness (0-100)
        t_min, t_max = OCCASION_FORMALITY_TARGET.get(occasion, (2, 3))
        target_f = (t_min + t_max) / 2.0 + prompt_signals["boost_formality"]
        occ_matches = sum(1 for it in combo if occasion in it.get("occasions", [])) / max(1, len(combo))
        avg_formality = sum(it.get("formality", 2) for it in core_items) / max(1, len(core_items))

        occasion_score = 52.0 + occ_matches * 42.0
        if avg_formality < t_min - 0.5:
            penalty = (t_min - avg_formality) * 14.0
            occasion_score -= penalty
            warnings.append(f"Reads slightly under-dressed for {OCCASION_LABELS.get(occasion, occasion)}.")
        elif avg_formality > t_max + 0.8:
            penalty = (avg_formality - t_max) * 10.0
            occasion_score -= penalty
            warnings.append(f"Reads slightly dressier than typical {OCCASION_LABELS.get(occasion, occasion)}.")
        else:
            occasion_score += 5.0

        # Check extreme single-item formality mismatch (e.g., running shoes with formal wool trousers)
        if occasion == "formal":
            for it in core_items:
                if it.get("formality", 2) <= 2:
                    occasion_score -= 12.0
                    warnings.append(f"{it['name']} may feel too casual for a formal dress code.")
                    critical_conflicts.append({"item_id": it["id"], "reason": "too casual for formal"})

        occasion_score = max(25.0, min(100.0, round(occasion_score, 1)))

        # 3. Color & Style Harmony (0-100)
        harmony_score, harmony_note = evaluate_color_harmony(combo)
        harmony_score = round(harmony_score, 1)

        # 4. User Preference Fit (0-100)
        pref_colors = {c.lower() for c in preferences.get("preferred_colors", [])}
        avoid_colors = {c.lower() for c in preferences.get("avoided_colors", [])}
        avoid_colors.update(prompt_signals["avoid_colors"])
        pref_colors.update(prompt_signals["preferred_colors"])
        style_profile = preferences.get("style_profile", "smart-casual")
        comfort_priority = int(preferences.get("comfort_priority", 3))

        pref_score = 72.0
        matched_pref_colors = 0
        for it in combo:
            c = it.get("primary_color", "").lower()
            if c in pref_colors:
                matched_pref_colors += 1
                pref_score += 4.5
            if c in avoid_colors:
                pref_score -= 18.0
                warnings.append(f"{it['name']} uses an avoided color ({c}).")
                critical_conflicts.append({"item_id": it["id"], "reason": f"avoided color {c}"})
            if style_profile in it.get("style_tags", []):
                pref_score += 3.5
            if comfort_priority >= 4 and it.get("fabric", "").lower() in BREATHABLE_FABRICS:
                pref_score += 2.0
            if not it.get("clean", True):
                warnings.append(f"Note: {it['name']} is currently marked as in laundry.")
                pref_score -= 8.0

        pref_score = max(25.0, min(100.0, round(pref_score, 1)))

        # 5. Freshness & Rotation (0-100)
        freshness_score = sum(it.get("_freshness", 75.0) for it in combo) / max(1, len(combo))
        freshness_score = max(30.0, min(100.0, round(freshness_score, 1)))

        # Weighted total suitability score
        total_score = round(
            weather_score * 0.28
            + occasion_score * 0.28
            + harmony_score * 0.20
            + pref_score * 0.14
            + freshness_score * 0.10,
            1,
        )

        # Build concise styling rationale
        reasons = [harmony_note]
        if weather_score >= 85:
            reasons.append(f"Thermal balance ({avg_warmth:.1f}/5 warmth) matches {round(temp_c)}°C {condition} conditions.")
        if occasion_score >= 85:
            reasons.append(f"Well-calibrated for {OCCASION_LABELS.get(occasion, occasion)} dress expectations.")
        if matched_pref_colors > 0:
            reasons.append(f"Incorporates {matched_pref_colors} of your preferred color(s).")
        if freshness_score >= 85:
            reasons.append("Fresh rotation—most pieces haven't been worn recently.")

        # Strip internal helper keys before returning
        clean_items = [{k: v for k, v in it.items() if not k.startswith("_")} for it in combo]

        # Generate swap alternatives per item
        swap_options: dict[str, list[dict[str, Any]]] = {}
        combo_ids = {it["id"] for it in clean_items}
        for it in clean_items:
            cat = "dress" if it.get("category") == "one-piece" else it.get("category", "top")
            alts = [
                {k: v for k, v in alt.items() if not k.startswith("_")}
                for alt in all_available.get(cat, [])
                if alt["id"] not in combo_ids
            ][:4]
            swap_options[it["id"]] = alts

        outfit_name = _generate_outfit_name(clean_items, occasion, condition)

        return {
            "name": outfit_name,
            "items": clean_items,
            "item_ids": [it["id"] for it in clean_items],
            "total_score": total_score,
            "breakdown": {
                "weather": weather_score,
                "occasion": occasion_score,
                "harmony": harmony_score,
                "preference": pref_score,
                "freshness": freshness_score,
            },
            "reasoning": " ".join(reasons),
            "warnings": list(dict.fromkeys(warnings)),
            "critical_conflicts": critical_conflicts,
            "swap_options": swap_options,
        }

    def _pick_diverse_top(self, evaluated: list[dict[str, Any]], k: int = 3) -> list[dict[str, Any]]:
        if len(evaluated) <= k:
            return evaluated
        chosen: list[dict[str, Any]] = [evaluated[0]]
        for cand in evaluated[1:]:
            if len(chosen) >= k:
                break
            cand_ids = set(cand["item_ids"])
            # Require at least 2 different core items vs already-chosen outfits for true variety
            too_similar = any(len(cand_ids - set(ch["item_ids"])) < 2 for ch in chosen)
            if not too_similar:
                chosen.append(cand)
        # Fill remaining if strict diversity left fewer than k
        for cand in evaluated:
            if len(chosen) >= k:
                break
            if cand not in chosen:
                chosen.append(cand)
        return chosen


def _generate_outfit_name(items: list[dict[str, Any]], occasion: str, condition: str) -> str:
    outer = next((it for it in items if it.get("category") == "outerwear"), None)
    top = next((it for it in items if it.get("category") in {"top", "dress", "one-piece"}), None)
    bottom = next((it for it in items if it.get("category") == "bottom"), None)

    anchor = outer or top or bottom
    color_word = anchor["primary_color"].capitalize() if anchor else "Curated"
    occ_title = {
        "casual": "Off-Duty",
        "work": "Studio",
        "formal": "Evening",
        "date": "After-Hours",
        "party": "Night-Out",
        "workout": "Active",
        "travel": "Transit",
    }.get(occasion, "Signature")

    if condition == "rainy" and outer:
        return f"Rain-Ready {color_word} Edit"
    if outer:
        sub = outer.get("subcategory", "Layer").capitalize()
        return f"{color_word} {sub} {occ_title} Look"
    if top and bottom:
        return f"{color_word} & {bottom['primary_color'].capitalize()} {occ_title}"
    return f"{color_word} {occ_title} Look"


# ---------------------------------------------------------------------------
# Optional LLM Enhancer (Gemini or OpenAI if API key present)
# ---------------------------------------------------------------------------

def _maybe_enhance_with_llm(
    outfits: list[dict[str, Any]],
    context: dict[str, Any],
    preferences: dict[str, Any],
) -> tuple[bool, str | None]:
    """Optionally polish stylist notes via Gemini or OpenAI API if env var is set."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not gemini_key and not openai_key:
        return False, None

    summary_payload = [
        {
            "index": idx,
            "name": o["name"],
            "score": o["total_score"],
            "items": [f"{it['name']} ({it['primary_color']} {it['fabric']})" for it in o["items"]],
        }
        for idx, o in enumerate(outfits)
    ]
    prompt = (
        "You are a concise luxury wardrobe stylist. Write a crisp 1-2 sentence styling note "
        "explaining why each outfit works for the context. Respond ONLY as a JSON array of objects "
        'with keys "index" (int) and "note" (string).\n'
        f"Occasion: {context['occasion']}, Weather: {context['temperature_c']}°C {context['weather_condition']}, "
        f"Style profile: {preferences.get('style_profile')}, Request: {context.get('user_prompt') or 'none'}.\n"
        f"Outfits: {json.dumps(summary_payload)}"
    )

    try:
        raw_text = ""
        provider = ""
        if gemini_key:
            provider = "Gemini"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}"
            body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        elif openai_key:
            provider = "OpenAI"
            url = "https://api.openai.com/v1/chat/completions"
            body = json.dumps({
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.6,
            }).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["choices"][0]["message"]["content"]

        match = re.search(r"\[.*\]", raw_text, re.DOTALL)
        if match:
            notes = json.loads(match.group(0))
            for entry in notes:
                idx = entry.get("index")
                note = entry.get("note", "").strip()
                if isinstance(idx, int) and 0 <= idx < len(outfits) and note:
                    outfits[idx]["reasoning"] = note
            return True, provider
    except Exception:
        return False, None

    return False, None


# ---------------------------------------------------------------------------
# Coordinator Orchestrating All Three Specialized Agents
# ---------------------------------------------------------------------------

class OutfitCoordinator:
    def __init__(self) -> None:
        self.wardrobe_agent = WardrobeAgent()
        self.planner_agent = PlannerAgent()
        self.suitability_agent = SuitabilityAgent()

    def recommend(
        self,
        all_items: list[dict[str, Any]],
        preferences: dict[str, Any],
        context: dict[str, Any],
        locked_ids: list[str] | None = None,
        include_laundry: bool = False,
    ) -> dict[str, Any]:
        locked_ids = [i for i in (locked_ids or []) if i]
        traces: list[dict[str, Any]] = []

        # Step 1: Wardrobe Manager Agent curates inventory
        buckets, w_trace = self.wardrobe_agent.curate_inventory(
            all_items, locked_ids, include_laundry=include_laundry
        )
        traces.append(w_trace)

        # Check minimum viable wardrobe
        has_base = (buckets["top"] and buckets["bottom"]) or buckets["dress"]
        if not has_base or not buckets["footwear"]:
            return {
                "outfits": [],
                "trace": traces,
                "candidates_evaluated": 0,
                "revisions": 0,
                "llm_enhanced": False,
                "message": "Not enough clean items across required categories (need top + bottom or dress, plus footwear). Try including laundry items or adding more pieces.",
            }

        # Step 2: Outfit Planner Agent generates candidate outfits
        candidates, p_trace = self.planner_agent.generate_candidates(
            buckets, context, preferences, locked_ids
        )
        traces.append(p_trace)

        # Step 3: Suitability Critic Agent audits candidates
        top_outfits, s_trace, feedback = self.suitability_agent.evaluate_all(
            candidates, context, preferences, buckets
        )
        traces.append(s_trace)

        # Step 4: Optional agentic revision loop if Critic flagged fixable conflicts
        revisions = 0
        total_evaluated = len(candidates)
        if feedback:
            revisions = 1
            rev_candidates, rp_trace = self.planner_agent.generate_candidates(
                buckets, context, preferences, locked_ids, feedback=feedback
            )
            traces.append(rp_trace)
            rev_outfits, rs_trace, _ = self.suitability_agent.evaluate_all(
                rev_candidates, context, preferences, buckets
            )
            traces.append(rs_trace)
            total_evaluated += len(rev_candidates)
            if rev_outfits and (not top_outfits or rev_outfits[0]["total_score"] >= top_outfits[0]["total_score"]):
                top_outfits = rev_outfits

        # Step 5: Optional LLM stylistic polish
        llm_ok, provider = _maybe_enhance_with_llm(top_outfits, context, preferences)
        if llm_ok and provider:
            traces.append({
                "agent": f"{provider} Stylist Refiner",
                "role": "Editorial Copy Enhancement",
                "status": "complete",
                "duration_ms": 0.0,
                "summary": f"Enriched outfit styling notes using live {provider} API.",
                "details": {"provider": provider},
            })

        # Clean internal conflict keys from response
        for o in top_outfits:
            o.pop("critical_conflicts", None)

        return {
            "outfits": top_outfits,
            "trace": traces,
            "candidates_evaluated": total_evaluated,
            "revisions": revisions,
            "llm_enhanced": llm_ok,
            "top_score": top_outfits[0]["total_score"] if top_outfits else 0.0,
            "message": None,
        }
