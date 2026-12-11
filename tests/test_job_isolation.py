import os
import tempfile
import unittest
from unittest.mock import patch

from modules.audio import AudioEngine
from modules.composer import Composer


class RenderWorkspaceTests(unittest.TestCase):
    def test_audio_and_composer_use_job_scoped_directories(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("modules.audio.os.getcwd", return_value=root), patch("modules.composer.os.getcwd", return_value=root):
                first_audio = AudioEngine(job_id="job-one")
                second_audio = AudioEngine(job_id="job-two")
                first_composer = Composer(job_id="job-one")
                second_composer = Composer(job_id="job-two")

            self.assertNotEqual(first_audio.output_dir, second_audio.output_dir)
            self.assertNotEqual(first_composer.temp_dir, second_composer.temp_dir)
            self.assertTrue(first_audio.output_dir.endswith(os.path.join("job-one", "audio")))
            self.assertTrue(second_composer.temp_dir.endswith(os.path.join("job-two", "temp")))

    def test_composer_aborts_when_any_scene_has_no_assets(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("modules.composer.os.getcwd", return_value=root):
                composer = Composer(job_id="missing-assets")
                scenes = [{"id": 1}, {"id": 2}]
                self.assertEqual(composer.render_all_scenes(scenes, [("a.mp4", "b.mp4"), None]), [])


if __name__ == "__main__":
    unittest.main()
