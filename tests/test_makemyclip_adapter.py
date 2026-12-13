import json
import tempfile
from pathlib import Path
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

    @patch("modules.editors.makemyclip.shutil.which", return_value="/usr/bin/clip")
    @patch("modules.editors.makemyclip.subprocess.run")
    def test_import_media_creates_timeline_project(self, run, which):
        final_dir = Path(self.tmp.name) / "final"
        final_dir.mkdir()
        video = final_dir / "short.mp4"
        video.write_bytes(b"mp4-content")
        self.editor.import_root = final_dir
        run.return_value = Mock(returncode=0, stdout="ok", stderr="")
        result = self.editor.import_media([video])
        self.assertTrue(result["ok"])
        self.assertEqual(result["imported"], ["short.mp4"])
        self.assertEqual(run.call_count, 2)
        self.assertTrue((Path(result["workspace"]) / "media" / "short.mp4").is_file())

    @patch("modules.editors.makemyclip.shutil.which", return_value="/usr/bin/clip")
    def test_import_media_rejects_files_outside_final_output_folder(self, which):
        outside = Path(self.tmp.name) / "outside.mp4"
        outside.write_bytes(b"video")
        result = self.editor.import_media([outside])
        self.assertFalse(result["ok"])
        self.assertIn("Only files inside", result["error"])

    def test_capabilities_do_not_claim_generation(self):
        caps = self.editor.capabilities()
        self.assertFalse(caps["generative_video"])
        self.assertIn("timeline", caps["features"])


if __name__ == "__main__":
    unittest.main()
