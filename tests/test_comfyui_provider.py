import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import requests

from modules.providers.comfyui import ComfyUIClient, ComfyUIError


class ComfyUIClientTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = ComfyUIClient(
            "http://comfy.test:8188", session=self.session, client_id="test-client"
        )

    def response(self, payload):
        response = Mock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        self.session.request.return_value = response
        return response

    def test_estimate_does_not_claim_infinite_or_free_compute(self):
        estimate = self.client.estimate({"workflow": {}})
        self.assertEqual(estimate["external_generation_cost"], 0)
        self.assertIsNone(estimate["estimated_duration_seconds"])
        self.assertIn("GPU time", estimate["note"])

    def test_submit_sends_workflow_and_returns_prompt_id(self):
        self.response({"prompt_id": "abc-123", "number": 4})
        prompt_id = self.client.submit({"workflow": {"1": {"class_type": "SaveImage"}}})
        self.assertEqual(prompt_id, "abc-123")
        args, kwargs = self.session.request.call_args
        self.assertEqual(args[:2], ("POST", "http://comfy.test:8188/prompt"))
        self.assertEqual(kwargs["json"]["client_id"], "test-client")
        self.assertIn("1", kwargs["json"]["prompt"])

    def test_submit_rejects_empty_workflow(self):
        with self.assertRaises(ValueError):
            self.client.submit({"workflow": {}})

    def test_submit_requires_prompt_id(self):
        self.response({"error": "invalid workflow"})
        with self.assertRaises(ComfyUIError):
            self.client.submit({"workflow": {"1": {}}})

    def test_completed_status_reads_history(self):
        self.response({"abc": {"status": {"status_str": "success", "completed": True},
                       "outputs": {"9": {"images": [{"filename": "frame.png"}]}}}})
        status = self.client.status("abc")
        self.assertEqual(status["state"], "completed")
        self.assertTrue(status["has_outputs"])

    def test_outputs_extract_images_and_video(self):
        self.response({"abc": {"outputs": {
            "4": {"images": [{"filename": "still.png", "subfolder": ""}]},
            "8": {"videos": [{"filename": "clip.mp4", "type": "output"}]},
        }}})
        outputs = self.client.outputs("abc")
        self.assertEqual([item["media_type"] for item in outputs], ["image", "video"])
        self.assertEqual(outputs[1]["filename"], "clip.mp4")

    def test_health_reports_unavailable_server(self):
        self.session.request.side_effect = requests.ConnectionError("offline")
        health = self.client.health()
        self.assertFalse(health["ok"])
        self.assertIn("offline", health["error"])

    def test_upload_image_returns_comfyui_input_reference(self):
        self.response({"name": "reference.png", "subfolder": "", "type": "input"})
        result = self.client.upload_image("../reference.png", b"fake-image-bytes")
        self.assertEqual(result["name"], "reference.png")
        args, kwargs = self.session.request.call_args
        self.assertEqual(args[1], "http://comfy.test:8188/upload/image")
        self.assertEqual(kwargs["files"]["image"][0], "reference.png")

    def test_upload_image_rejects_unsupported_extension(self):
        with self.assertRaises(ValueError):
            self.client.upload_image("payload.exe", b"content")

    def test_wait_for_completion_polls_until_success(self):
        self.client.status = Mock(side_effect=[
            {"state": "queued"},
            {"state": "completed", "completed": True},
        ])
        with __import__("unittest").mock.patch("modules.providers.comfyui.time.sleep"):
            result = self.client.wait_for_completion("abc", timeout=2, poll_interval=0.2)
        self.assertEqual(result["state"], "completed")

    def test_wait_for_completion_raises_on_failed_job(self):
        self.client.status = Mock(return_value={"state": "failed", "status": {"status_str": "error"}})
        with self.assertRaises(ComfyUIError):
            self.client.wait_for_completion("abc", timeout=2)

    def test_download_output_writes_file_safely(self):
        response = Mock()
        response.headers = {"Content-Length": "4"}
        response.iter_content.return_value = [b"data"]
        response.raise_for_status.return_value = None
        self.session.get.return_value = response
        with tempfile.TemporaryDirectory() as tmp:
            path = self.client.download_output(
                {"filename": "clip.mp4", "subfolder": "video", "type": "output"},
                str(Path(tmp) / "clip.mp4"),
            )
            self.assertEqual(Path(path).read_bytes(), b"data")
        response.close.assert_called_once()

    def test_download_output_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.client.download_output(
                    {"filename": "clip.mp4", "subfolder": "../secret", "type": "output"},
                    str(Path(tmp) / "clip.mp4"),
                )

    def test_cancel_deletes_only_requested_queued_job(self):
        self.response({"deleted": ["abc"]})
        self.assertTrue(self.client.cancel("abc"))
        args, kwargs = self.session.request.call_args
        self.assertEqual(args[1], "http://comfy.test:8188/queue")
        self.assertEqual(kwargs["json"], {"delete": ["abc"]})


if __name__ == "__main__":
    unittest.main()
