import unittest

from modules.asset_manager import AssetManager


class WikimediaRelevanceTests(unittest.TestCase):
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

    def test_generic_mood_terms_do_not_validate_a_portrait(self):
        query = "mysterious dramatic cinematic scene"
        page = {"title": "File:Portrait of a man.jpg"}
        metadata = {"ImageDescription": {"value": "Portrait of a man"}}
        self.assertFalse(AssetManager._is_relevant_candidate(query, page, metadata))


if __name__ == "__main__":
    unittest.main()
