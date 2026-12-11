import unittest

from modules.brain import ContentBrain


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


if __name__ == "__main__":
    unittest.main()
