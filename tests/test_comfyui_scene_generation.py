import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from modules.asset_manager import AssetManager


class ComfySceneGenerationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.manager = AssetManager(job_id="comfy-scene-test")
        self.manager.assets_dir = self.tmp.name
        workflow_dir = Path(self.tmp.name) / "studio" / "workflows"
        workflow_dir.mkdir(parents=True)
        self.workflow = {
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "old prompt"}},
            "55": {"class_type": "Wan22ImageToVideoLatent",
                   "inputs": {"width": 1280, "height": 704, "length": 121}},
        }
        (workflow_dir / "wan-test.json").write_text(
            json.dumps(self.workflow), encoding="utf-8"
        )
        self.manager.comfyui = Mock()
        self.manager.comfyui.submit.return_value = "prompt-001"
        self.manager.comfyui.wait_for_completion.return_value = {"state": "completed"}
        self.manager.comfyui.outputs.return_value = [
            {"media_type": "video", "filename": "ComfyUI_00001.mp4",
             "subfolder": "", "type": "output"}
        ]
        def download(output, destination):
            Path(destination).write_bytes(b"mock-video")
            return destination
        self.manager.comfyui.download_output.side_effect = download
        self.env = patch.dict(os.environ, {
            "STUDIO_DATA_DIR": str(Path(self.tmp.name) / "studio"),
            "COMFYUI_SCENE_WORKFLOW_ID": "wan-test",
            "COMFYUI_SCENE_PROMPT_NODE_ID": "6",
            "COMFYUI_SCENE_PROMPT_INPUT": "text",
            "COMFYUI_SCENE_WIDTH": "704",
            "COMFYUI_SCENE_HEIGHT": "1280",
            "COMFYUI_SCENE_FRAMES": "81",
            "COMFYUI_SCENE_TIMEOUT_SECONDS": "90",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_generates_vertical_video_with_subject_prompt(self):
        path = self.manager.render_comfy_scene_clip(
            "Pompeii eruption and Roman street", "scene_1_a.mp4"
        )
        self.assertTrue(Path(path).is_file())
        submitted = self.manager.comfyui.submit.call_args.args[0]["workflow"]
        self.assertIn("Pompeii eruption", submitted["6"]["inputs"]["text"])
        self.assertEqual(submitted["55"]["inputs"]["width"], 704)
        self.assertEqual(submitted["55"]["inputs"]["height"], 1280)
        self.assertEqual(submitted["55"]["inputs"]["length"], 81)
        self.manager.comfyui.wait_for_completion.assert_called_once()
        self.assertEqual(self.manager._generation_provenance[0]["workflow"], "wan-test")
        self.assertEqual(self.manager._generation_provenance[0]["resolution"], {"width": 704, "height": 1280})
        self.manager._save_generation_provenance()
        provenance = json.loads(Path(self.manager.provenance_path).read_text(encoding="utf-8"))
        self.assertEqual(provenance["generated_assets"][0]["output_file"], "scene_1_a.mp4")

    def test_ai_first_preference_is_read_from_environment(self):
        with patch.dict(os.environ, {"COMFYUI_PREFER_AI_SCENES": "true"}):
            self.assertTrue(self.manager._prefer_ai_scenes())

    def test_ai_first_mode_generates_before_stock_search(self):
        self.manager.render_comfy_scene_clip = Mock(side_effect=["ai-a.mp4", "ai-b.mp4"])
        self.manager.search_image = Mock()
        self.manager._prefer_ai_scenes = Mock(return_value=True)
        result = self.manager.get_videos([{
            "id": 1, "visual_1": "ship at sea", "visual_2": "ship in storm"
        }])
        self.assertEqual(result, [("ai-a.mp4", "ai-b.mp4")])
        self.manager.search_image.assert_not_called()

    def test_no_workflow_means_no_generation(self):
        with patch.dict(os.environ, {"COMFYUI_SCENE_WORKFLOW_ID": "", "COMFYUI_SCENE_WORKFLOW_FILE": ""}):
            self.assertIsNone(self.manager.render_comfy_scene_clip("test", "test.mp4"))
            self.manager.comfyui.submit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
