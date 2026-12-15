import tempfile
import unittest
from pathlib import Path

from modules.character_library import CharacterLibrary, CharacterLibraryError


def profile(character_id="wu_zetian", name="Wu Zetian"):
    return {
        "id": character_id,
        "name": name,
        "identity": {"appearance_prompt": "Same face, hairstyle, costume silhouette and color palette."},
        "assets": {"model": f"assets/characters/{character_id}/character.glb"},
        "rig": {"format": "glb", "skeleton": "ara3d"},
        "animations": {"walk": "Walk", "idle": "Idle"},
        "voice": {"language": "zh-CN", "profile_id": "wu-voice"},
    }


class CharacterLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.library = CharacterLibrary(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_register_get_and_list(self):
        self.library.register(profile())
        self.assertEqual(self.library.get("wu_zetian")["name"], "Wu Zetian")
        self.assertEqual([x["id"] for x in self.library.list()], ["wu_zetian"])

    def test_duplicate_requires_explicit_update(self):
        self.library.register(profile())
        with self.assertRaises(CharacterLibraryError):
            self.library.register(profile())
        self.library.update("wu_zetian", {"name": "Empress Wu"})
        self.assertEqual(self.library.get("wu_zetian")["name"], "Empress Wu")

    def test_cast_resolution_and_duplicate_detection(self):
        self.library.register(profile())
        self.library.register(profile("general_li", "General Li"))
        self.assertEqual(len(self.library.resolve_cast(["wu_zetian", "general_li"])), 2)
        with self.assertRaises(CharacterLibraryError):
            self.library.resolve_cast(["wu_zetian", "wu_zetian"])

    def test_rejects_unsafe_asset_paths(self):
        bad = profile()
        bad["assets"]["model"] = "../../outside.glb"
        with self.assertRaises(CharacterLibraryError):
            self.library.register(bad)

    def test_requires_visual_identity_lock(self):
        bad = profile()
        bad["identity"] = {}
        with self.assertRaises(CharacterLibraryError):
            self.library.register(bad)

    def test_asset_status_reports_missing_files(self):
        self.library.register(profile())
        self.assertFalse(self.library.asset_status("wu_zetian")["model"])


if __name__ == "__main__":
    unittest.main()
