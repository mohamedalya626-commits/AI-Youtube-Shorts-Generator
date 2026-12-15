import os
import tempfile
import unittest

from flask import Flask

from modules.series_platform.service import SeriesProjectService
from modules.series_platform.web import series_bp


class SeriesProjectServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.service = SeriesProjectService(self.tmp.name)
        self.project = self.service.create_project({
            "title": "Neon Ascendant",
            "genre": "modern",
            "time_period": "Present day",
            "location": "Tunis",
            "world_rules": ["Modern technology exists."],
            "power_rules": ["The hero controls gravity."],
        })

    def tearDown(self):
        self.tmp.cleanup()

    def test_project_and_character_are_persisted(self):
        character = self.service.add_character(self.project["id"], {
            "name": "Sami", "role": "Overpowered protagonist",
            "description": "A student hiding his powers.",
            "appearance": "Modern streetwear, black hair.",
            "scenario_context": "A supernatural attack at a university in Tunis.",
            "abilities": ["Gravity control"],
        })
        loaded = self.service.get_project(self.project["id"])
        self.assertEqual(loaded["characters"][0]["id"], character["id"])
        prompt = self.service.build_prompt(self.project["id"], character["id"])
        self.assertIn("GENRE: modern", prompt)
        self.assertIn("Gravity control", prompt)
        self.assertIn("The hero controls gravity.", prompt)

    def test_mixed_genre_requires_subgenre(self):
        with self.assertRaises(ValueError):
            self.service.create_project({"title": "Mixed", "genre": "mixed"})

    def test_flask_routes_enforce_three_approvals(self):
        app = Flask(__name__, template_folder="../../templates")
        app.secret_key = "test-only"
        app.config["TESTING"] = True
        app.register_blueprint(series_bp)
        app.extensions["series_project_service"] = self.service
        client = app.test_client()
        character = self.service.add_character(self.project["id"], {
            "name": "Sami", "role": "Hero", "description": "Student with hidden power.",
            "appearance": "Contemporary clothes.",
            "scenario_context": "A modern city scene.",
        })
        start = client.post(
            f"/api/series/projects/{self.project['id']}/characters/{character['id']}/approval"
        )
        self.assertEqual(start.status_code, 200)
        first = client.post("/api/series/approval/answer", json={
            "project_id": self.project["id"], "character_id": character["id"], "answer": "yes"
        })
        self.assertEqual(first.json["stage"], 1)
        second = client.post("/api/series/approval/answer", json={
            "project_id": self.project["id"], "character_id": character["id"], "answer": "yes"
        })
        self.assertEqual(second.json["stage"], 2)
        premature = client.post("/api/series/approval/answer", json={
            "project_id": self.project["id"], "character_id": character["id"], "answer": "yes"
        })
        self.assertEqual(premature.status_code, 400)
        final = client.post("/api/series/approval/answer", json={
            "project_id": self.project["id"], "character_id": character["id"], "answer": "OK"
        })
        self.assertTrue(final.json["can_generate"])


if __name__ == "__main__":
    unittest.main()
