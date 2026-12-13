import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules.brain import ContentBrain, _model_candidates, _generate


class SanitizeScriptTests(unittest.TestCase):
    def test_drops_invalid_scenes_and_renumbers_valid_scenes(self):
        raw = [
            None,
            {"id": 99, "text": "  First scene  ", "visual_1": "old map"},
            {"id": 2, "text": "   "},
            {"text": "Second scene", "visual_2": "ancient ruins"},
        ]

        result = ContentBrain._sanitize(raw)

        self.assertEqual([scene["id"] for scene in result], [1, 2])
        self.assertEqual([scene["text"] for scene in result], ["First scene", "Second scene"])
        self.assertEqual(result[0]["visual_1"], "old map")

    def test_returns_none_for_non_list_or_empty_usable_scenes(self):
        self.assertIsNone(ContentBrain._sanitize({"text": "not a list"}))
        self.assertIsNone(ContentBrain._sanitize([None, {"text": "  "}]))


    def test_fallback_models_are_unique_and_configurable(self):
        with patch.dict(os.environ, {
            "GEMINI_MODEL": "model-primary",
            "GEMINI_FALLBACK_MODELS": "model-backup, model-third,model-backup",
        }, clear=False):
            self.assertEqual(
                _model_candidates(),
                ["model-primary", "model-backup", "model-third"],
            )

    def test_daily_quota_on_primary_uses_next_model(self):
        class FakeModels:
            def __init__(self):
                self.calls = []

            def generate_content(self, model, contents, config=None):
                self.calls.append(model)
                if model == "model-primary":
                    raise RuntimeError("generate_content_free_tier_requests quota exceeded")
                return SimpleNamespace(text="ok")

        class FakeClient:
            def __init__(self):
                self.models = FakeModels()

        client = FakeClient()
        with patch("modules.brain._get_client", return_value=client):
            with patch("modules.brain._model_candidates", return_value=["model-primary", "model-backup"]):
                result = _generate("test prompt")
        self.assertEqual(result.text, "ok")
        self.assertEqual(client.models.calls, ["model-primary", "model-backup"])

    def test_script_cache_avoids_second_gemini_request(self):
        scene = [{"id": 1, "text": "A short test scene", "visual_1": "historic ship", "visual_2": "archival ship photo"}]
        response = SimpleNamespace(text=json.dumps(scene))
        with tempfile.TemporaryDirectory() as cache_dir:
            with patch.dict(os.environ, {"SCRIPT_CACHE_DIR": cache_dir}, clear=False):
                with patch("modules.brain._generate", return_value=response) as generate:
                    brain = ContentBrain()
                    first = brain.generate_script("Test topic", lang="ar-TN")
                    second = brain.generate_script("Test topic", lang="ar-TN")
        self.assertEqual(first, second)
        self.assertEqual(generate.call_count, 1)



    def test_offline_visuals_are_specific_to_named_historical_topics(self):
        mary = ContentBrain._offline_script("The Mary Celeste mystery", "ar-TN")
        pompeii = ContentBrain._offline_script("Pompeii and Mount Vesuvius", "ar-TN")
        self.assertTrue(all("Mary Celeste" in scene["visual_1"] for scene in mary))
        self.assertTrue(all("Mary Celeste" in scene["visual_2"] for scene in mary))
        self.assertTrue(all("Pompeii" in scene["visual_1"] or "Vesuvius" in scene["visual_1"] for scene in pompeii))
        self.assertTrue(all("Pompeii" in scene["visual_2"] or "Vesuvius" in scene["visual_2"] for scene in pompeii))

    def test_offline_script_is_used_and_cached_when_all_models_fail(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            with patch.dict(os.environ, {"SCRIPT_CACHE_DIR": cache_dir}, clear=False):
                with patch("modules.brain._generate", side_effect=RuntimeError("daily quota exhausted")) as generate:
                    brain = ContentBrain()
                    first = brain.generate_script("A test mystery", lang="ar-TN")
                    second = brain.generate_script("A test mystery", lang="ar-TN")
        self.assertEqual(len(first), 8)
        self.assertTrue(all(scene.get("offline_fallback") for scene in first))
        self.assertEqual(first, second)
        self.assertEqual(generate.call_count, 1)

if __name__ == "__main__":
    unittest.main()
