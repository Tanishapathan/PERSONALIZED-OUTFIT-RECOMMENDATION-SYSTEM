# Atelier AI — Personalized Outfit Recommendation System

> A production-ready, multi-agent wardrobe management and outfit recommendation application that plans harmonious looks from available clothing, occasion, weather, and personal style preferences — complete with an auditable critique-and-revise agent pipeline.

![Python](https://img.shields.io/badge/Python-3.13-24344D?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-1B1A18?style=flat-square&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-546A7B?style=flat-square&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Deploy-Docker%20%7C%20Render-9E5D3B?style=flat-square&logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-unittest%20passing-3F6650?style=flat-square)

---

## Why This Project Stands Out

- **Multi-Agent AI Architecture (Not Just a Simple Filter)** — Coordinates three specialized agents (**Wardrobe Manager**, **Outfit Planner**, and **Suitability Critic**) with a real **revision loop** whenever conflicts (e.g., rain-sensitive fabric, overheating, avoided color, formality mismatch) are detected.
- **Full Transparency & Explainability** — Every recommendation returns an auditable **Agent Pipeline Trace** (per-agent summaries, execution timings, revision count) and a 5-axis suitability breakdown.
- **Zero-Key Local Mode + Optional Live LLM** — Runs 100% locally with deterministic domain intelligence (color theory, thermal modeling, rotation freshness). Optionally enriches stylist notes when `GEMINI_API_KEY` or `OPENAI_API_KEY` is configured.
- **Production Engineering Rigor** — REST API with structured `/api/docs`, security headers (`nosniff`, `DENY`, `strict-origin-when-cross-origin`), global JSON error handlers, Gunicorn/Docker/Render deployment blueprints, and automated unit + integration tests using an isolated database.

---

## System Architecture

```mermaid
flowchart LR
    UI["Editorial Web UI\n(HTML / CSS / ES Modules + SVG Garments)"] --> API["Flask REST API\n(app.py + Security Headers)"]
    API --> COORD["OutfitCoordinator"]
    COORD --> W["1. Wardrobe Manager Agent\n(Inventory, Laundry, Freshness, Gap Analysis, NL Parse)"]
    W --> P["2. Outfit Planner Agent\n(Color Theory, Formality, Locked Pieces, Prompt Intent)"]
    P --> S["3. Suitability Critic Agent\n(5-Axis Audit: Weather, Occasion, Harmony, Fit, Freshness)"]
    S -->|Conflict Flagged| P
    S -->|Approved Top 3| API
    API --> DB[("SQLite DB\n(Wardrobe, Prefs, Outfits, Agent Logs)")]
    API --> WX["Open-Meteo Weather API\n(Graceful Offline Fallback)"]
```

### Suitability Scoring Weights

| Dimension | Weight | What It Audits |
|---|---|---|
| Weather Readiness | 28% | Warmth vs. temperature, rain/wind protection, fabric breathability |
| Occasion Fit | 28% | Formality range alignment & single-item dress-code conflicts |
| Color & Style Harmony | 20% | Neutral-anchor, tonal, analogous, complementary, and pattern balance |
| User Preference Fit | 14% | Preferred vs. avoided colors, style profile, comfort priority, prompt rules |
| Freshness & Rotation | 10% | Laundry gating and days since last worn |

---

## Key Features

- **Outfit Studio** — Occasion & weather selectors (plus live city weather via Open-Meteo), locked/must-include items, natural-language mood prompt, live agent pipeline trace, top 3 ranked cards with **live item swapping & re-scoring**, save to Lookbook, and "Wear Today" tracking.
- **My Wardrobe** — Full CRUD, **AI Quick-Add** natural-language parser (e.g., *"navy wool overcoat for formal winter nights"*), category/favorite/laundry/search filters, optional photo upload, and dynamic SVG garment illustrations matching exact color and pattern.
- **Lookbook & Agent Logs** — Saved outfit library with wear counters and an auditable history of every multi-agent execution.
- **Style Profile & Health Analysis** — Personal preferences paired with automated category/occasion coverage charts, neutral ratio, under-worn gems, and actionable gap recommendations.
- **Built-in Architecture Viewer** — Click **Architecture** in the app header (or visit `/api/docs`) to inspect agents, stack, and REST endpoints live.

---

## REST API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service & agent readiness probe |
| `GET` | `/api/docs` | Structured architecture & API metadata |
| `GET` / `POST` | `/api/wardrobe` | List or create wardrobe items |
| `PUT` / `DELETE` | `/api/wardrobe/<id>` | Update or delete a wardrobe item |
| `POST` | `/api/wardrobe/parse` | Parse natural language into garment attributes |
| `GET` | `/api/wardrobe/analyze` | Wardrobe health score & gap report |
| `GET` / `PUT` | `/api/preferences` | Read or update user style preferences |
| `GET` | `/api/weather?city=...` | Live Open-Meteo weather lookup with fallback |
| `POST` | `/api/recommend` | Execute full multi-agent recommendation pipeline |
| `POST` | `/api/outfits/score` | Re-score a swapped/custom outfit live |
| `GET` / `POST` | `/api/outfits` | List or save outfits to Lookbook |
| `POST` / `DELETE` | `/api/outfits/<id>[/favorite\|/wear]` | Favorite, log wear, or delete saved outfit |
| `GET` | `/api/logs` | Execution audit trail of multi-agent runs |

---

## Run Locally & Run Tests

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run automated tests (isolated temp DB)
python -m unittest discover -s tests -v

# 3. Start the server (reachable on laptop & phone on same Wi-Fi)
python app.py
```

### Run with Docker

```powershell
docker build -t atelier-ai .
docker run -p 5000:5000 atelier-ai
```

### Deploy Permanently (Free 24/7 HTTPS URL for Recruiters & Mobile)

This repository includes `render.yaml`, `Procfile`, and `Dockerfile`:

1. Push this folder to a GitHub repository.
2. Go to [render.com](https://render.com) → **New +** → **Blueprint** (or **Web Service**).
3. Select the repository — Render detects `render.yaml` automatically and deploys with Gunicorn + `/api/health` checks.
4. Share the generated `https://atelier-ai-outfit-recommender.onrender.com` URL on your resume, LinkedIn, and phone!

*(Optional)* Add `GEMINI_API_KEY` or `OPENAI_API_KEY` in environment variables to enable live LLM editorial styling notes.

---

## Project Structure

```text
app.py                  # Flask REST API, security headers, error handlers & static server
render.yaml             # One-click Render Blueprint deployment
Dockerfile              # Production container image (Python 3.13 + Gunicorn)
Procfile                # Heroku / Railway process config
requirements.txt        # Minimal dependencies (Flask, Gunicorn)
.env.example            # Optional LLM & server configuration template
backend/
  db.py                 # SQLite schema, CRUD layer & 24-piece starter wardrobe
  agents.py             # WardrobeAgent, PlannerAgent, SuitabilityAgent & Coordinator
  weather.py            # Open-Meteo weather integration with offline fallback
frontend/
  index.html            # 4-tab UI + System Architecture modal
  styles.css            # Warm editorial responsive design system
  garments.js           # Color- and pattern-aware SVG garment illustrations
  app.js                # State management, API client & live interactions
tests/
  test_app.py           # Automated unit & integration test suite
```
