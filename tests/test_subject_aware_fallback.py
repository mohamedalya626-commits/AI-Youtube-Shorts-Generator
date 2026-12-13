import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from modules.asset_manager import AssetManager


class SubjectAwareFallbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.manager = AssetManager(job_id="fallback-test")
        self.manager.assets_dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_ship_query_creates_detailed_illustration(self):
        path = self.manager.render_fallback_image(
            {"id": 1, "visual_1": "Mary Celeste sailing ship at sea"}, "ship.png"
        )
        self.assertTrue(Path(path).is_file())
        with Image.open(path) as image:
            self.assertEqual(image.size, (1080, 1920))
            self.assertGreater(len(image.getcolors(1080 * 1920) or []), 100)

    def test_volcano_and_ship_fallbacks_are_distinct(self):
        ship = self.manager.render_fallback_image(
            {"id": 2, "visual_1": "Atlantic sailing ship"}, "ship.png", 0
        )
        volcano = self.manager.render_fallback_image(
            {"id": 3, "visual_1": "Pompeii Mount Vesuvius eruption"}, "volcano.png", 0
        )
        with Image.open(ship) as a, Image.open(volcano) as b:
            self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_graphic_clip_uses_image_renderer(self):
        self.manager.render_image_clip = lambda image, filename, duration=6, variant=0: (
            (image, filename, duration, variant)
        )
        result = self.manager.render_text_fallback_clip(
            {"id": 4, "visual_1": "Roman ruins Pompeii", "text": "story"}, "clip.mp4"
        )
        self.assertEqual(result[1], "clip.mp4")
        self.assertTrue(Path(result[0]).is_file())


if __name__ == "__main__":
    unittest.main()
