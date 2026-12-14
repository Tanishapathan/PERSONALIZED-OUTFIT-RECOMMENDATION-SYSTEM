"""Automated test suite for Atelier AI backend and multi-agent pipeline."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

# Use an isolated temporary database so tests never touch user data
_TMP_DB = Path(tempfile.gettempdir()) / "atelier_test.db"
if _TMP_DB.exists():
    _TMP_DB.unlink()

import backend.db as db  # noqa: E402

db.DB_PATH = _TMP_DB

import app as atelier  # noqa: E402


class AtelierAITestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        db.init_db()
        cls.client = atelier.app.test_client()

    @classmethod
    def tearDownClass(cls) -> None:
        if _TMP_DB.exists():
            try:
                _TMP_DB.unlink()
            except OSError:
                pass

    def test_health_and_security_headers(self) -> None:
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        data = resp.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(len(data["agents"]), 3)

    def test_api_docs_endpoint(self) -> None:
        resp = self.client.get("/api/docs")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(len(data["agents"]), 3)
        self.assertGreaterEqual(len(data["endpoints"]), 10)

    def test_seeded_wardrobe_loaded(self) -> None:
        resp = self.client.get("/api/wardrobe")
        self.assertEqual(resp.status_code, 200)
        items = resp.get_json()["items"]
        self.assertGreaterEqual(len(items), 20)

    def test_wardrobe_quick_add_parse_and_crud(self) -> None:
        parsed_resp = self.client.post(
            "/api/wardrobe/parse",
            json={"text": "navy wool overcoat for formal winter nights"},
        )
        self.assertEqual(parsed_resp.status_code, 200)
        parsed = parsed_resp.get_json()["parsed"]
        self.assertEqual(parsed["category"], "outerwear")
        self.assertEqual(parsed["primary_color"], "navy")
        self.assertEqual(parsed["fabric"], "wool")

        create_resp = self.client.post("/api/wardrobe", json=parsed)
        self.assertEqual(create_resp.status_code, 201)
        item_id = create_resp.get_json()["item"]["id"]

        update_resp = self.client.put(f"/api/wardrobe/{item_id}", json={"favorite": True})
        self.assertEqual(update_resp.status_code, 200)
        self.assertTrue(update_resp.get_json()["item"]["favorite"])

        del_resp = self.client.delete(f"/api/wardrobe/{item_id}")
        self.assertEqual(del_resp.status_code, 200)

    def test_multi_agent_recommendation_and_prompt_constraints(self) -> None:
        resp = self.client.post(
            "/api/recommend",
            json={
                "occasion": "work",
                "weather_condition": "rainy",
                "temperature_c": 12,
                "user_prompt": "client meeting, avoid black",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(len(data["outfits"]), 3)
        self.assertGreaterEqual(len(data["trace"]), 3)
        top = data["outfits"][0]
        self.assertGreater(top["total_score"], 75)
        self.assertTrue(all(it["primary_color"] != "black" for it in top["items"]))

    def test_swap_rescore_endpoint(self) -> None:
        items = self.client.get("/api/wardrobe").get_json()["items"]
        sample_ids = [items[0]["id"], items[7]["id"], items[16]["id"]]
        resp = self.client.post(
            "/api/outfits/score",
            json={
                "item_ids": sample_ids,
                "occasion": "casual",
                "weather_condition": "mild",
                "temperature_c": 20,
            },
        )
        self.assertEqual(resp.status_code, 200)
        outfit = resp.get_json()["outfit"]
        self.assertIn("breakdown", outfit)
        self.assertGreater(outfit["total_score"], 0)

    def test_saved_outfits_lifecycle(self) -> None:
        items = self.client.get("/api/wardrobe").get_json()["items"]
        item_ids = [items[0]["id"], items[7]["id"], items[16]["id"]]
        save_resp = self.client.post(
            "/api/outfits",
            json={
                "name": "Test Look",
                "occasion": "work",
                "weather_condition": "mild",
                "temperature_c": 20,
                "item_ids": item_ids,
                "total_score": 88.5,
                "breakdown": {"weather": 90, "occasion": 90, "harmony": 85, "preference": 88, "freshness": 85},
                "reasoning": "Balanced smart casual test outfit.",
            },
        )
        self.assertEqual(save_resp.status_code, 201)
        oid = save_resp.get_json()["outfit"]["id"]

        fav_resp = self.client.post(f"/api/outfits/{oid}/favorite")
        self.assertTrue(fav_resp.get_json()["outfit"]["is_favorite"])

        wear_resp = self.client.post(f"/api/outfits/{oid}/wear")
        self.assertEqual(wear_resp.get_json()["outfit"]["worn_count"], 1)

        self.assertEqual(self.client.delete(f"/api/outfits/{oid}").status_code, 200)

    def test_wardrobe_health_analysis(self) -> None:
        resp = self.client.get("/api/wardrobe/analyze")
        self.assertEqual(resp.status_code, 200)
        analysis = resp.get_json()["analysis"]
        self.assertGreaterEqual(analysis["health_score"], 20)
        self.assertIn("counts_by_category", analysis)

    def test_missing_api_returns_json_404(self) -> None:
        resp = self.client.get("/api/does-not-exist")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("error", resp.get_json())

    def test_static_frontend_assets(self) -> None:
        for path in ("/", "/styles.css", "/app.js", "/garments.js"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Failed serving {path}")


if __name__ == "__main__":
    unittest.main()
