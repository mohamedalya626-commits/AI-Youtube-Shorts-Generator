import unittest
from unittest.mock import patch

from modules.asset_manager import AssetManager


class WikimediaRelevanceTests(unittest.TestCase):
    def test_search_skips_a_visual_already_used_in_this_video(self):
        manager = AssetManager(job_id="duplicate-visual-test")
        first_title = "File:Mary Celeste sailing ship A.jpg"
        second_title = "File:Mary Celeste sailing ship B.jpg"
        first_page_url = "https://commons.wikimedia.org/wiki/" + first_title.replace(" ", "_")
        pages = []
        for index, title in enumerate((first_title, second_title)):
            pages.append({
                "title": title,
                "imageinfo": [{
                    "mime": "image/jpeg",
                    "thumburl": f"https://images.example/{index}.jpg",
                    "extmetadata": {
                        "LicenseShortName": {"value": "CC BY-SA 4.0"},
                        "ImageDescription": {"value": "Mary Celeste historic sailing ship"},
                    },
                }],
            })
        response = unittest.mock.Mock()
        response.json.return_value = {"query": {"pages": pages}}
        manager.session = unittest.mock.Mock()
        manager.session.get.return_value = response

        selected = manager.search_image(
            "Mary Celeste sailing ship", exclude_urls={first_page_url}
        )
        self.assertEqual(selected["title"], second_title)

    def test_exact_subject_match_beats_unrelated_image(self):
        query = "Mary Celeste sailing ship"
        relevant_page = {"title": "File:Mary Celeste ship at sea.jpg"}
        unrelated_page = {"title": "File:Caroline Foster portrait 1917.jpg"}
        metadata = {
            "ImageDescription": {"value": "Historic sailing vessel at sea"}
        }

        relevant_score = AssetManager._candidate_score(query, relevant_page, metadata)
        unrelated_score = AssetManager._candidate_score(
            query, unrelated_page, {"ImageDescription": {"value": "Portrait of a woman"}}
        )

        self.assertGreater(relevant_score, unrelated_score)

    def test_description_terms_are_used_when_title_is_generic(self):
        query = "Pompeii ancient Roman ruins"
        page = {"title": "File:Ancient ruins photograph.jpg"}
        metadata = {
            "ImageDescription": {
                "value": "Excavated Roman buildings in Pompeii, Italy"
            }
        }

        score = AssetManager._candidate_score(query, page, metadata)
        self.assertGreater(score, 0)
        self.assertTrue(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_unrelated_portrait_is_rejected_even_if_commons_returns_it_first(self):
        query = "Mary Celeste sailing ship Atlantic"
        page = {"title": "File:Woman portrait in studio.jpg"}
        metadata = {
            "ImageDescription": {"value": "Portrait of a woman in a studio"},
            "Categories": {"value": "People, portraits, women"},
        }
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_exact_subject_terms_are_required(self):
        query = "Pompeii Roman archaeological site"
        page = {"title": "File:Generic Italian woman portrait.jpg"}
        metadata = {"ImageDescription": {"value": "Portrait in Italy"}}
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_modern_submarine_is_rejected_for_1872_sailing_ship(self):
        query = "Mary Celeste 1872 19th century sailing ship cabin"
        page = {"title": "File:USS Cod Captain's Cabin.jpg"}
        metadata = {
            "ImageDescription": {"value": "Interior of a World War II submarine cabin"},
            "Categories": {"value": "USS Cod submarine ship interiors"},
        }
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_generic_ocean_sunset_is_rejected_for_mary_celeste(self):
        query = "Mary Celeste Atlantic Ocean 1872 19th century sailing ship"
        page = {"title": "File:Sunset over a calm tropical ocean.jpg"}
        metadata = {"ImageDescription": {"value": "Beautiful calm ocean at sunset"}}
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_vesuvius_painting_is_valid_for_pompeii_eruption_scene(self):
        query = "Mount Vesuvius eruption 79 AD Pompeii painting"
        page = {"title": "File:Joseph Wright Vesuvius in eruption.jpg"}
        metadata = {"ImageDescription": {"value": "Mount Vesuvius erupting near Naples"}}
        self.assertTrue(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_wrong_named_volcano_is_rejected(self):
        query = "Mount Vesuvius eruption 79 AD Pompeii"
        page = {"title": "File:Mount Etna volcano crater.jpg"}
        metadata = {"ImageDescription": {"value": "Mount Etna volcanic crater in Sicily"}}
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_modern_hms_warship_is_rejected_for_19th_century_scene(self):
        query = "Atlantic 1872 19th century sailing vessel"
        page = {"title": "File:HMS Edinburgh in Rough Weather MOD 45155256.jpg"}
        metadata = {
            "ImageDescription": {"value": "Royal Navy modern warship in rough weather"},
            "Categories": {"value": "Royal Navy destroyers modern naval ships"},
        }
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))

    def test_generic_mood_terms_do_not_validate_a_portrait(self):
        query = "mysterious dramatic cinematic scene"
        page = {"title": "File:Portrait of a man.jpg"}
        metadata = {"ImageDescription": {"value": "Portrait of a man"}}
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))



    def test_missing_commons_images_use_text_motion_fallback(self):
        manager = AssetManager(job_id="fallback-test")
        scene = {"id": 1, "text": "A documented mystery with an unexpected answer."}
        with patch.object(manager, "search_image", return_value=None), \
             patch.object(manager, "render_text_fallback_clip", side_effect=["fallback-a.mp4", "fallback-b.mp4"]) as fallback, \
             patch.object(manager, "_save_attributions"):
            result = manager.get_videos([scene])
        self.assertEqual(result, [("fallback-a.mp4", "fallback-b.mp4")])
        self.assertEqual(fallback.call_count, 2)

    def test_single_relevant_image_gets_alternate_camera_move(self):
        manager = AssetManager(job_id="single-image-test")
        record = {"title": "File:Mary Celeste ship.jpg", "mime": "image/jpeg",
                  "metadata": {}, "url": "https://example.invalid/image.jpg"}
        with patch.object(manager, "search_image", side_effect=[record, None]), \
             patch.object(manager, "download_image", return_value="ship.jpg"), \
             patch.object(manager, "render_image_clip", side_effect=["primary.mp4", "alternate.mp4"]) as render, \
             patch.object(manager, "_record_attribution"), \
             patch.object(manager, "_save_attributions"):
            result = manager.get_videos([{"id": 1, "text": "A ship vanished."}])
        self.assertEqual(result, [("primary.mp4", "alternate.mp4")])
        self.assertEqual(render.call_args.kwargs.get("variant"), 1)

if __name__ == "__main__":
    unittest.main()
