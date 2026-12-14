"""Live weather helper using Open-Meteo (free, no API key required) with graceful fallback."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

# WMO Weather interpretation codes mapped to Atelier AI condition tags
WMO_TO_CONDITION = {
    0: ("sunny", "Clear sky"),
    1: ("sunny", "Mainly clear"),
    2: ("cloudy", "Partly cloudy"),
    3: ("cloudy", "Overcast"),
    45: ("cloudy", "Foggy"),
    48: ("cloudy", "Rime fog"),
    51: ("rainy", "Light drizzle"),
    53: ("rainy", "Moderate drizzle"),
    55: ("rainy", "Dense drizzle"),
    61: ("rainy", "Light rain"),
    63: ("rainy", "Moderate rain"),
    65: ("rainy", "Heavy rain"),
    71: ("cold", "Light snow"),
    73: ("cold", "Moderate snow"),
    75: ("cold", "Heavy snow"),
    80: ("rainy", "Rain showers"),
    81: ("rainy", "Moderate showers"),
    82: ("rainy", "Heavy showers"),
    95: ("rainy", "Thunderstorm"),
}


def fetch_weather(city: str) -> dict[str, Any]:
    """Fetch current weather for a city using Open-Meteo, or return a clear fallback flag."""
    city = (city or "").strip()
    if not city:
        return {"ok": False, "error": "Please enter a city name."}

    try:
        geo_url = (
            "https://geocoding-api.open-meteo.com/v1/search?name="
            + urllib.parse.quote(city)
            + "&count=1&language=en&format=json"
        )
        with urllib.request.urlopen(geo_url, timeout=6) as resp:
            geo = json.loads(resp.read().decode("utf-8"))

        results = geo.get("results") or []
        if not results:
            return {"ok": False, "error": f"City '{city}' not found."}

        loc = results[0]
        lat, lon = loc["latitude"], loc["longitude"]
        resolved_name = loc.get("name", city)
        country = loc.get("country", "")

        wx_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,weather_code,wind_speed_10m,relative_humidity_2m"
            "&temperature_unit=celsius&wind_speed_unit=kmh"
        )
        with urllib.request.urlopen(wx_url, timeout=6) as resp:
            wx = json.loads(resp.read().decode("utf-8"))

        current = wx.get("current", {})
        temp_c = round(float(current.get("temperature_2m", 18.0)), 1)
        code = int(current.get("weather_code", 1))
        wind_kmh = round(float(current.get("wind_speed_10m", 0.0)), 1)
        humidity = int(current.get("relative_humidity_2m", 50))

        condition, label = WMO_TO_CONDITION.get(code, ("mild", "Mild"))
        if condition in {"sunny", "cloudy"}:
            if temp_c <= 8:
                condition = "cold"
            elif temp_c >= 28:
                condition = "hot"
            elif wind_kmh >= 28:
                condition = "windy"
            elif 16 <= temp_c <= 22 and condition == "cloudy":
                condition = "mild"

        return {
            "ok": True,
            "live": True,
            "city": f"{resolved_name}, {country}" if country else resolved_name,
            "temperature_c": temp_c,
            "condition": condition,
            "description": label,
            "wind_kmh": wind_kmh,
            "humidity": humidity,
        }
    except Exception as exc:
        return {
            "ok": False,
            "live": False,
            "error": f"Live weather unavailable offline ({type(exc).__name__}). Use manual controls below.",
        }
