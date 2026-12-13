import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.asset_manager import AssetManager


class MusicAttributionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.manager = AssetManager(job_id="music-credit-test")
        self.manager.attribution_path = str(Path(self.tmp.name) / "credits.txt")
        self.music = Path(self.tmp.name) / "ambient.mp3"
        self.music.write_bytes(b"music")

    def tearDown(self):
        self.tmp.cleanup()

    def test_music_license_sidecar_is_referenced_in_credits(self):
        license_file = Path(str(self.music) + ".license.txt")
        license_file.write_text("Creator: Example; License: CC BY 4.0", encoding="utf-8")
        with patch.dict(os.environ, {"BACKGROUND_MUSIC_FILE": str(self.music)}):
            self.manager._save_attributions()
        text = Path(self.manager.attribution_path).read_text(encoding="utf-8")
        self.assertIn("ambient.mp3", text)
        self.assertIn("ambient.mp3.license.txt", text)

    def test_missing_music_license_is_flagged(self):
        with patch.dict(os.environ, {"BACKGROUND_MUSIC_FILE": str(self.music)}):
            self.manager._save_attributions()
        text = Path(self.manager.attribution_path).read_text(encoding="utf-8")
        self.assertIn("verify rights before publishing", text)


if __name__ == "__main__":
    unittest.main()
