import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import webapp
from modules.studio_service import StudioService


class StudioRoutesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fake_client = Mock()
        self.fake_client.health.return_value = {"ok": True, "provider": "comfyui"}
        self.fake_client.submit.return_value = "test-prompt"
        self.fake_client.status.return_value = {"state": "queued", "completed": False}
        self.fake_client.outputs.return_value = []
        self.fake_client.cancel.return_value = True
        self.fake_client.upload_image.return_value = {"name": "reference.png", "subfolder": "", "type": "input"}
        self.old_studio = webapp.studio
        self.old_editor = webapp.editor
        self.old_project_root = webapp.PROJECT_ROOT
        webapp.PROJECT_ROOT = self.tmp.name
        final_dir = Path(self.tmp.name) / "assets" / "final"
        final_dir.mkdir(parents=True)
        (final_dir / "latest.mp4").write_bytes(b"video")
        model_dir = Path(self.tmp.name) / "models"
        model_dir.mkdir()
        (model_dir / "catalog.json").write_text(json.dumps({
            "models": [
                {"id": "wan2.2-ti2v-5b", "name": "Wan"},
                {"id": "qwen2.5-3b", "name": "Qwen"}
            ]
        }), encoding="utf-8")
        self.fake_editor = Mock()
        self.fake_editor.health.return_value = {"ok": True, "installed": True}
        self.fake_editor.doctor.return_value = {"ok": True, "report": {"ffmpeg": True}}
        self.fake_editor.start_ui.return_value = {"ok": True, "url": "http://127.0.0.1:5573"}
        self.fake_editor.import_media.return_value = {"ok": True, "count": 1, "workspace": "project"}
        webapp.editor = self.fake_editor
        webapp.studio = StudioService(self.tmp.name, client=self.fake_client)
        webapp.app.config.update(TESTING=True)
        self.client = webapp.app.test_client()

    def tearDown(self):
        webapp.studio = self.old_studio
        webapp.editor = self.old_editor
        webapp.PROJECT_ROOT = self.old_project_root
        self.tmp.cleanup()

    def test_studio_page_loads(self):
        response = self.client.get("/studio")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"AI Video Studio", response.data)

    def test_editor_health_doctor_and_start(self):
        health = self.client.get("/api/studio/editor/health")
        self.assertTrue(health.get_json()["ok"])
        doctor = self.client.post("/api/studio/editor/doctor")
        self.assertTrue(doctor.get_json()["ok"])
        started = self.client.post("/api/studio/editor/start")
        self.assertEqual(started.get_json()["url"], "http://127.0.0.1:5573")

    def test_output_proxy_rejects_path_traversal(self):
        self.client.post("/api/studio/workflows", json={
            "name": "test-flow", "workflow": {"1": {"class_type": "SaveImage", "inputs": {}}}
        })
        self.client.post("/api/studio/jobs", json={"workflow_id": "test-flow"})
        self.fake_client.status.return_value = {"state": "completed", "completed": True}
        self.fake_client.outputs.return_value = [{
            "filename": "secret.png", "subfolder": "../private",
            "type": "output", "media_type": "image"
        }]
        response = self.client.get("/api/studio/jobs/test-prompt/outputs/0")
        self.assertEqual(response.status_code, 404)
        self.fake_client.session.get.assert_not_called()

    def test_import_latest_render_to_timeline(self):
        response = self.client.post("/api/studio/editor/import-latest")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["count"], 1)
        self.fake_editor.import_media.assert_called_once()

    def test_health_endpoint(self):
        response = self.client.get("/api/studio/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])

    def test_workflow_save_and_job_submit(self):
        workflow = {"1": {"class_type": "SaveImage", "inputs": {}}}
        saved = self.client.post("/api/studio/workflows", json={
            "name": "test-flow", "workflow": workflow
        })
        self.assertEqual(saved.status_code, 201)
        started = self.client.post("/api/studio/jobs", json={"workflow_id": "test-flow"})
        self.assertEqual(started.status_code, 202)
        self.assertEqual(started.get_json()["job"]["prompt_id"], "test-prompt")

    def test_model_catalogue_endpoint(self):
        response = self.client.get("/api/studio/models")
        self.assertEqual(response.status_code, 200)
        models = response.get_json()["models"]
        self.assertTrue(any(model["id"] == "wan2.2-ti2v-5b" for model in models))
        self.assertTrue(any(model["id"] == "qwen2.5-3b" for model in models))

    def test_local_llm_health_endpoint(self):
        with patch("webapp.OllamaClient") as client_class:
            client_class.return_value.health.return_value = {
                "ok": True, "provider": "ollama", "model": "qwen2.5:3b",
                "model_available": True, "installed_models": ["qwen2.5:3b"]
            }
            response = self.client.get("/api/studio/llm/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["model_available"])

    def test_scene_generation_settings_api(self):
        workflow = {
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "positive"}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "negative"}},
        }
        self.client.post("/api/studio/workflows", json={"name": "wan", "workflow": workflow})
        details = self.client.get("/api/studio/workflows/wan")
        self.assertEqual(len(details.get_json()["prompt_candidates"]), 2)
        saved = self.client.post("/api/studio/scene-generation", json={
            "workflow_id": "wan", "prompt_node_id": "6", "prompt_input": "text", "prefer_ai": True
        })
        self.assertTrue(saved.get_json()["ok"])
        current = self.client.get("/api/studio/scene-generation")
        self.assertEqual(current.get_json()["settings"]["prompt_node_id"], "6")
        self.assertTrue(current.get_json()["settings"]["prefer_ai"])

    def test_upload_reference_image(self):
        response = self.client.post(
            "/api/studio/upload-image",
            data={"image": (io.BytesIO(b"image-data"), "reference.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["image"]["name"], "reference.png")

    def test_submit_requires_saved_workflow(self):
        response = self.client.post("/api/studio/jobs", json={"workflow_id": "missing"})
        self.assertEqual(response.status_code, 404)

    def test_job_status_endpoint(self):
        self.client.post("/api/studio/workflows", json={
            "name": "test-flow", "workflow": {"1": {"class_type": "SaveImage", "inputs": {}}}
        })
        self.client.post("/api/studio/jobs", json={"workflow_id": "test-flow"})
        response = self.client.get("/api/studio/jobs/test-prompt")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["state"], "queued")


if __name__ == "__main__":
    unittest.main()
