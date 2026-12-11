import unittest
from unittest.mock import Mock, patch

from modules.asset_manager import AssetManager


class WikimediaAssetTests(unittest.TestCase):
    def test_manager_does_not_require_pexels_key(self):
        manager = AssetManager(job_id="unit-test-no-key")
        self.assertTrue(manager.assets_dir.endswith("unit-test-no-key/video"))

    def test_clean_query_removes_unsafe_characters(self):
        self.assertEqual(
            AssetManager._clean_query("Mary Celeste!!! <script>"),
            "Mary Celeste script",
        )

    def test_search_image_ignores_unsupported_or_unlicensed_files(self):
        manager = AssetManager(job_id="unit-test-search")
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "query": {
                "pages": [
                    {
                        "title": "File:Logo.svg",
                        "imageinfo": [{
                            "mime": "image/svg+xml",
                            "thumburl": "https://example.test/logo.svg",
                            "extmetadata": {"LicenseShortName": {"value": "CC BY 4.0"}},
                        }],
                    },
                    {
                        "title": "File:Unknown license.jpg",
                        "imageinfo": [{
                            "mime": "image/jpeg",
                            "thumburl": "https://example.test/no-license.jpg",
                            "extmetadata": {},
                        }],
                    },
                    {
                        "title": "File:Mary Celeste sailing ship.jpg",
                        "imageinfo": [{
                            "mime": "image/jpeg",
                            "thumburl": "https://example.test/ship.jpg",
                            "extmetadata": {
                                "LicenseShortName": {"value": "CC BY 4.0"},
                                "Artist": {"value": "Example photographer"},
                                "ImageDescription": {"value": "The Mary Celeste sailing ship at sea"},
                            },
                        }],
                    },
                ]
            }
        }
        with patch.object(manager.session, "get", return_value=response):
            result = manager.search_image("Mary Celeste sailing ship")

        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "File:Mary Celeste sailing ship.jpg")
        self.assertEqual(result["license"], "CC BY 4.0")

    def test_get_videos_keeps_composer_pair_interface(self):
        manager = AssetManager(job_id="unit-test-pairs")
        record = {
            "title": "File:Example.jpg",
            "metadata": {"LicenseShortName": {"value": "CC0"}},
            "license": "CC0",
            "page_url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
        }
        with patch.object(manager, "search_image", return_value=record), \
             patch.object(manager, "download_image", return_value="/tmp/example.jpg"), \
             patch.object(manager, "render_image_clip", side_effect=[
                 "/tmp/scene_1_a.mp4", "/tmp/scene_1_b.mp4"
             ]), \
             patch.object(manager, "_save_attributions"):
            pairs = manager.get_videos([{
                "id": 1,
                "visual_1": "old ship",
                "visual_2": "ocean",
            }])

        self.assertEqual(pairs, [("/tmp/scene_1_a.mp4", "/tmp/scene_1_b.mp4")])


if __name__ == "__main__":
    unittest.main()
