"""Atelier AI — Personalized Outfit Recommendation System (Web Server & REST API)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

from backend import db, weather
from backend.agents import OutfitCoordinator

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT_DIR / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
app.config["JSON_SORT_KEYS"] = False
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024  # 4 MB max upload

coordinator = OutfitCoordinator()
db.init_db()


# ---------------------------------------------------------------------------
# Security Headers & Global Error Handlers
# ---------------------------------------------------------------------------

@app.after_request
def add_security_headers(response: Any) -> Any:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.errorhandler(404)
def handle_404(_err: Any) -> Any:
    if request.path.startswith("/api/"):
        return jsonify({"error": "Endpoint not found."}), 404
    return send_from_directory(str(FRONTEND_DIR), "index.html")


@app.errorhandler(413)
def handle_413(_err: Any) -> Any:
    return jsonify({"error": "Payload too large (max 4 MB)."}), 413


@app.errorhandler(500)
def handle_500(_err: Any) -> Any:
    return jsonify({"error": "Internal server error."}), 500


# ---------------------------------------------------------------------------
# Static Frontend & API Docs
# ---------------------------------------------------------------------------

@app.route("/")
def index() -> Any:
    return send_from_directory(str(FRONTEND_DIR), "index.html")


@app.route("/api/docs")
def api_docs() -> Any:
    return jsonify({
        "name": "Atelier AI — Personalized Outfit Recommendation System",
        "version": "1.0.0",
        "architecture": "Coordinator + 3 Specialized AI Agents (Critique-and-Revise Loop)",
        "agents": [
            {"name": "Wardrobe Manager Agent", "responsibility": "Inventory curation, laundry gating, rotation freshness, gap analysis, NL quick-add parsing"},
            {"name": "Outfit Planner Agent", "responsibility": "Color harmony theory, occasion formality targeting, locked item constraints, revision passes"},
            {"name": "Suitability Critic Agent", "responsibility": "5-axis suitability scoring (Weather 28%, Occasion 28%, Harmony 20%, Style Fit 14%, Freshness 10%), conflict detection"},
        ],
        "endpoints": [
            {"method": "GET", "path": "/api/health", "summary": "Service & agent readiness check"},
            {"method": "GET/POST", "path": "/api/wardrobe", "summary": "List or create wardrobe items"},
            {"method": "PUT/DELETE", "path": "/api/wardrobe/<id>", "summary": "Update or delete a wardrobe item"},
            {"method": "POST", "path": "/api/wardrobe/parse", "summary": "Parse natural language garment description"},
            {"method": "GET", "path": "/api/wardrobe/analyze", "summary": "Wardrobe health score & gap report"},
            {"method": "GET/PUT", "path": "/api/preferences", "summary": "Read or update user style preferences"},
            {"method": "GET", "path": "/api/weather?city=...", "summary": "Live Open-Meteo weather lookup with fallback"},
            {"method": "POST", "path": "/api/recommend", "summary": "Run multi-agent outfit recommendation pipeline"},
            {"method": "POST", "path": "/api/outfits/score", "summary": "Re-score swapped/custom outfit live"},
            {"method": "GET/POST", "path": "/api/outfits", "summary": "List or save outfits to Lookbook"},
            {"method": "POST/DELETE", "path": "/api/outfits/<id>", "summary": "Favorite, wear, or delete saved outfit"},
            {"method": "GET", "path": "/api/logs", "summary": "Audit history of multi-agent runs"},
        ],
    })


@app.route("/api/health")
def api_health() -> Any:
    return jsonify({
        "status": "ok",
        "app": "Atelier AI",
        "agents": [
            "Wardrobe Manager Agent",
            "Outfit Planner Agent",
            "Suitability Critic Agent",
        ],
        "llm_configured": bool(os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")),
    })


# ---------------------------------------------------------------------------
# Wardrobe CRUD & AI Quick-Add
# ---------------------------------------------------------------------------

@app.route("/api/wardrobe", methods=["GET"])
def api_list_wardrobe() -> Any:
    return jsonify({"items": db.list_items()})


@app.route("/api/wardrobe", methods=["POST"])
def api_create_wardrobe_item() -> Any:
    data = request.get_json(silent=True) or {}
    if not str(data.get("name", "")).strip():
        return jsonify({"error": "Item name is required."}), 400
    item = db.create_item(data)
    return jsonify({"item": item}), 201


@app.route("/api/wardrobe/<item_id>", methods=["PUT", "PATCH"])
def api_update_wardrobe_item(item_id: str) -> Any:
    data = request.get_json(silent=True) or {}
    item = db.update_item(item_id, data)
    if not item:
        return jsonify({"error": "Item not found."}), 404
    return jsonify({"item": item})


@app.route("/api/wardrobe/<item_id>", methods=["DELETE"])
def api_delete_wardrobe_item(item_id: str) -> Any:
    ok = db.delete_item(item_id)
    if not ok:
        return jsonify({"error": "Item not found."}), 404
    return jsonify({"deleted": True, "id": item_id})


@app.route("/api/wardrobe/parse", methods=["POST"])
def api_parse_wardrobe_item() -> Any:
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"error": "Provide a description to parse."}), 400
    parsed = coordinator.wardrobe_agent.quick_add_parse(text)
    return jsonify({"parsed": parsed})


@app.route("/api/wardrobe/analyze", methods=["GET"])
def api_analyze_wardrobe() -> Any:
    items = db.list_items()
    analysis = coordinator.wardrobe_agent.analyze_wardrobe(items)
    return jsonify({"analysis": analysis})


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------

@app.route("/api/preferences", methods=["GET"])
def api_get_preferences() -> Any:
    return jsonify({"preferences": db.get_preferences()})


@app.route("/api/preferences", methods=["PUT", "PATCH"])
def api_update_preferences() -> Any:
    data = request.get_json(silent=True) or {}
    prefs = db.update_preferences(data)
    return jsonify({"preferences": prefs})


# ---------------------------------------------------------------------------
# Weather
# ---------------------------------------------------------------------------

@app.route("/api/weather", methods=["GET"])
def api_weather() -> Any:
    city = request.args.get("city", "").strip()
    if not city:
        city = db.get_preferences().get("default_city", "San Francisco")
    return jsonify(weather.fetch_weather(city))


# ---------------------------------------------------------------------------
# Multi-Agent Outfit Recommendations
# ---------------------------------------------------------------------------

@app.route("/api/recommend", methods=["POST"])
def api_recommend() -> Any:
    data = request.get_json(silent=True) or {}
    occasion = str(data.get("occasion", "casual")).lower()
    weather_condition = str(data.get("weather_condition", "mild")).lower()
    try:
        temperature_c = float(data.get("temperature_c", 20.0))
    except (TypeError, ValueError):
        temperature_c = 20.0
    user_prompt = str(data.get("user_prompt", "")).strip()
    locked_ids = data.get("locked_ids") or []
    include_laundry = bool(data.get("include_laundry", False))

    all_items = db.list_items()
    preferences = db.get_preferences()
    context = {
        "occasion": occasion,
        "weather_condition": weather_condition,
        "temperature_c": temperature_c,
        "user_prompt": user_prompt,
    }

    result = coordinator.recommend(
        all_items=all_items,
        preferences=preferences,
        context=context,
        locked_ids=locked_ids,
        include_laundry=include_laundry,
    )

    log_entry = db.log_agent_run({
        "occasion": occasion,
        "weather_condition": weather_condition,
        "temperature_c": temperature_c,
        "user_prompt": user_prompt,
        "trace": result.get("trace", []),
        "top_score": result.get("top_score"),
        "candidates_evaluated": result.get("candidates_evaluated", 0),
        "revisions": result.get("revisions", 0),
        "llm_enhanced": result.get("llm_enhanced", False),
    })
    result["log_id"] = log_entry["id"]
    result["context"] = context
    return jsonify(result)


@app.route("/api/outfits/score", methods=["POST"])
def api_score_custom_outfit() -> Any:
    """Re-score a custom/swapped outfit live using the Suitability Critic Agent."""
    data = request.get_json(silent=True) or {}
    item_ids = data.get("item_ids") or []
    items_map = {it["id"]: it for it in db.list_items()}
    combo = [items_map[i] for i in item_ids if i in items_map]
    if not combo:
        return jsonify({"error": "No valid items provided."}), 400

    all_items = db.list_items()
    preferences = db.get_preferences()
    context = {
        "occasion": str(data.get("occasion", "casual")).lower(),
        "weather_condition": str(data.get("weather_condition", "mild")).lower(),
        "temperature_c": float(data.get("temperature_c", 20.0)),
        "user_prompt": str(data.get("user_prompt", "")).strip(),
    }
    buckets, _ = coordinator.wardrobe_agent.curate_inventory(all_items, item_ids, include_laundry=True)
    results, _, _ = coordinator.suitability_agent.evaluate_all([combo], context, preferences, buckets)
    outfit = results[0]
    outfit.pop("critical_conflicts", None)
    return jsonify({"outfit": outfit})


# ---------------------------------------------------------------------------
# Saved Outfits & Agent Run Logs
# ---------------------------------------------------------------------------

@app.route("/api/outfits", methods=["GET"])
def api_list_outfits() -> Any:
    return jsonify({"outfits": db.list_saved_outfits()})


@app.route("/api/outfits", methods=["POST"])
def api_save_outfit() -> Any:
    data = request.get_json(silent=True) or {}
    if not data.get("item_ids"):
        return jsonify({"error": "Outfit must include items."}), 400
    saved = db.save_outfit(data)
    return jsonify({"outfit": saved}), 201


@app.route("/api/outfits/<outfit_id>/favorite", methods=["POST"])
def api_toggle_outfit_favorite(outfit_id: str) -> Any:
    outfit = db.toggle_outfit_favorite(outfit_id)
    if not outfit:
        return jsonify({"error": "Outfit not found."}), 404
    return jsonify({"outfit": outfit})


@app.route("/api/outfits/<outfit_id>/wear", methods=["POST"])
def api_wear_outfit(outfit_id: str) -> Any:
    outfit = db.mark_outfit_worn(outfit_id)
    if not outfit:
        return jsonify({"error": "Outfit not found."}), 404
    return jsonify({"outfit": outfit})


@app.route("/api/outfits/<outfit_id>", methods=["DELETE"])
def api_delete_outfit(outfit_id: str) -> Any:
    ok = db.delete_saved_outfit(outfit_id)
    if not ok:
        return jsonify({"error": "Outfit not found."}), 404
    return jsonify({"deleted": True, "id": outfit_id})


@app.route("/api/wear-items", methods=["POST"])
def api_wear_items() -> Any:
    data = request.get_json(silent=True) or {}
    ids = data.get("item_ids") or []
    updated = db.mark_items_worn(ids)
    return jsonify({"updated": updated})


@app.route("/api/logs", methods=["GET"])
def api_list_logs() -> Any:
    return jsonify({"logs": db.list_agent_logs(limit=25)})


if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    print(f"\n  Atelier AI running at http://127.0.0.1:{port} (bound to {host})\n")
    app.run(host=host, port=port, debug=False)
