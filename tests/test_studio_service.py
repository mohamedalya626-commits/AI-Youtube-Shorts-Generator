import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from modules.studio_service import StudioService, StudioValidationError


class StudioServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = Mock()
        self.service = StudioService(self.tmp.name, client=self.client)

    def tearDown(self):
        self.tmp.cleanup()

    def valid_workflow(self):
        return {"1": {"class_type": "SaveImage", "inputs": {"filename_prefix": "test"}}}

    def test_save_and_list_workflow(self):
        saved = self.service.save_workflow("My Test Flow", self.valid_workflow())
        self.assertEqual(saved["id"], "my-test-flow")
        self.assertEqual(saved["nodes"], 1)
        self.assertEqual(self.service.list_workflows()[0]["id"], "my-test-flow")
        self.assertEqual(self.service.get_workflow("my-test-flow"), self.valid_workflow())

    def test_rejects_non_api_workflow(self):
        with self.assertRaises(StudioValidationError):
            self.service.save_workflow("bad", {"1": {"inputs": {}}})

    def test_rejects_path_traversal_names(self):
        self.assertEqual(self.service._slug("../../evil"), "evil")
        # Names are normalised into a safe filename, never used as raw paths.
        saved = self.service.save_workflow("../../evil", self.valid_workflow())
        self.assertTrue((Path(self.tmp.name) / "workflows" / "evil.json").is_file())

    def test_workflow_details_lists_prompt_candidates(self):
        workflow = {
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "positive"}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "negative"}},
            "8": {"class_type": "SaveVideo", "inputs": {}},
        }
        self.service.save_workflow("wan", workflow)
        details = self.service.workflow_details("wan")
        self.assertEqual(len(details["prompt_candidates"]), 2)
        self.assertEqual(details["prompt_candidates"][0]["id"], "6")

    def test_scene_generation_settings_are_persisted(self):
        self.service.save_workflow("wan", {
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "positive"}}
        })
        settings = self.service.set_scene_generation("wan", "6", "text", True)
        self.assertEqual(settings["workflow_id"], "wan")
        self.assertTrue(settings["prefer_ai"])
        self.assertEqual(self.service.scene_generation_settings(), settings)

    def test_scene_generation_rejects_invalid_prompt_node(self):
        self.service.save_workflow("wan", {
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "positive"}}
        })
        with self.assertRaises(StudioValidationError):
            self.service.set_scene_generation("wan", "99", "text")

    def test_submit_persists_job(self):
        self.service.save_workflow("test", self.valid_workflow())
        self.client.submit.return_value = "prompt-123"
        result = self.service.submit("test")
        self.assertEqual(result["prompt_id"], "prompt-123")
        self.client.submit.assert_called_once()
        self.client.status.return_value = {"state": "completed", "completed": True}
        self.client.outputs.return_value = [{"filename": "render.mp4", "media_type": "video"}]
        job = self.service.get_job("prompt-123")
        self.assertEqual(job["state"], "completed")
        self.assertEqual(job["outputs"][0]["filename"], "render.mp4")

    def test_unknown_job_is_not_cancellable(self):
        with self.assertRaises(KeyError):
            self.service.cancel("not-a-job")

    def test_job_records_survive_service_restart(self):
        self.service.save_workflow("test", self.valid_workflow())
        self.client.submit.return_value = "prompt-persist"
        self.service.submit("test")
        new_service = StudioService(self.tmp.name, client=self.client)
        self.client.status.return_value = {"state": "queued"}
        job = new_service.get_job("prompt-persist")
        self.assertEqual(job["workflow_id"], "test")


if __name__ == "__main__":
    unittest.main()
