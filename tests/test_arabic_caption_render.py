import tempfile
import unittest
from pathlib import Path

from PIL import Image

from modules.composer import Composer


class ArabicCaptionRenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.composer = Composer(job_id="arabic-caption-test")
        self.composer.temp_dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_arabic_caption_is_rendered_as_transparent_png(self):
        path = self.composer._render_caption_image({
            "id": 1,
            "duration": 4,
            "text": "اختفاء سفينة ماري سيليست في المحيط الأطلسي سنة 1872",
        })
        self.assertTrue(path)
        self.assertTrue(Path(path).is_file())
        with Image.open(path) as image:
            self.assertEqual(image.mode, "RGBA")
            self.assertEqual(image.size, (1080, 420))
            alpha = image.getchannel("A")
            self.assertGreater(alpha.getbbox()[2], 0)

    def test_empty_caption_does_not_create_overlay(self):
        self.assertIsNone(self.composer._render_caption_image({"id": 2, "text": "  "}))

    def test_mixed_arabic_latin_and_numbers_shapes_without_error(self):
        shaped = self.composer._shape_caption_line("Wan 2.2 - بومباي 79م")
        self.assertTrue(shaped)


if __name__ == "__main__":
    unittest.main()
