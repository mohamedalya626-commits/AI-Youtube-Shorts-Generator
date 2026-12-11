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


if __name__ == "__main__":
    unittest.main()
