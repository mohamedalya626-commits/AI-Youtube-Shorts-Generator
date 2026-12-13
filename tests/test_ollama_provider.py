import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests

from modules.providers.ollama import OllamaClient, OllamaError
from modules import brain


class OllamaProviderTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = OllamaClient(
            "http://ollama.test:11434", "qwen2.5:3b", session=self.session
        )

    def response(self, payload):
        result = Mock()
        result.json.return_value = payload
        result.raise_for_status.return_value = None
        return result

    def test_health_reports_installed_model(self):
        self.session.get.return_value = self.response({
            "models": [{"name": "qwen2.5:3b"}, {"name": "llama3:8b"}]
        })
        health = self.client.health()
        self.assertTrue(health["ok"])
        self.assertTrue(health["model_available"])

    def test_generate_uses_json_mode(self):
        self.session.post.return_value = self.response({"response": '{"scenes": []}'})
        result = self.client.generate("Return JSON", json_mode=True)
        self.assertEqual(result.text, '{"scenes": []}')
        payload = self.session.post.call_args.kwargs["json"]
        self.assertEqual(payload["format"], "json")
        self.assertFalse(payload["stream"])

    def test_empty_response_is_rejected(self):
        self.session.post.return_value = self.response({"response": ""})
        with self.assertRaises(OllamaError):
            self.client.generate("hello")

    def test_explicit_ollama_provider_skips_gemini(self):
        fake = Mock()
        fake.generate.return_value = SimpleNamespace(text='{"ok":true}')
        with patch.dict("os.environ", {"LLM_PROVIDER": "ollama"}), \
             patch("modules.brain.OllamaClient", return_value=fake), \
             patch("modules.brain._get_client", side_effect=AssertionError("Gemini must not run")):
            result = brain._generate("prompt", json_mode=True)
        self.assertEqual(result.text, '{"ok":true}')
        fake.generate.assert_called_once_with("prompt", json_mode=True)

    def test_auto_provider_falls_back_to_ollama_when_gemini_key_missing(self):
        fake = Mock()
        fake.generate.return_value = SimpleNamespace(text="local response")
        with patch.dict("os.environ", {"LLM_PROVIDER": "auto", "OLLAMA_MODEL": "qwen2.5:3b"}), \
             patch("modules.brain._get_client", side_effect=RuntimeError("no Gemini key")), \
             patch("modules.brain.OllamaClient", return_value=fake):
            result = brain._generate("prompt")
        self.assertEqual(result.text, "local response")


if __name__ == "__main__":
    unittest.main()
