import json
import tempfile
import unittest
from unittest.mock import Mock, patch

from modules.editors.makemyclip import MakeMyClipEditor


class MakeMyClipEditorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.editor = MakeMyClipEditor(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    @patch("modules.editors.makemyclip.shutil.which", return_value=None)
    def test_health_reports_missing_editor(self, which):
        health = self.editor.health()
        self.assertFalse(health["ok"])
        self.assertFalse(health["installed"])
        self.assertIn("Node.js 24+", health["install"])

    @patch("modules.editors.makemyclip.shutil.which", return_value="/usr/bin/clip")
    def test_health_reports_installed_editor(self, which):
        health = self.editor.health()
        self.assertTrue(health["ok"])
        self.assertEqual(health["executable"], "/usr/bin/clip")

    @patch("modules.editors.makemyclip.shutil.which", return_value="/usr/bin/clip")
    @patch("modules.editors.makemyclip.subprocess.run")
    def test_doctor_parses_json(self, run, which):
        run.return_value = Mock(returncode=0, stdout='{"ffmpeg": true}', stderr="")
        result = self.editor.doctor()
        self.assertTrue(result["ok"])
        self.assertTrue(result["report"]["ffmpeg"])
        run.assert_called_once_with(
            ["clip", "doctor", "--json"], cwd=self.tmp.name,
            capture_output=True, text=True, timeout=90, check=False
        )

    @patch("modules.editors.makemyclip.shutil.which", return_value=None)
    def test_start_ui_does_not_download_or_launch_if_missing(self, which):
        result = self.editor.start_ui()
        self.assertFalse(result["ok"])
        self.assertFalse(result["installed"])

    def test_capabilities_do_not_claim_generation(self):
        caps = self.editor.capabilities()
        self.assertFalse(caps["generative_video"])
        self.assertIn("timeline", caps["features"])


if __name__ == "__main__":
    unittest.main()
