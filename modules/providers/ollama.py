"""Local Ollama LLM adapter for script and metadata generation."""
from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any, Mapping

import requests


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        session: requests.Session | None = None,
    ):
        self.base_url = (base_url or os.getenv(
            "OLLAMA_URL", "http://127.0.0.1:11434"
        )).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        self.timeout = float(timeout or os.getenv("OLLAMA_TIMEOUT_SECONDS", "600"))
        self.session = session or requests.Session()

    def health(self) -> Mapping[str, Any]:
        try:
            response = self.session.get(
                self.base_url + "/api/tags", timeout=min(self.timeout, 15)
            )
            response.raise_for_status()
            data = response.json()
            models = data.get("models", []) if isinstance(data, dict) else []
            names = [item.get("name") for item in models if isinstance(item, dict)]
            return {
                "ok": True,
                "provider": "ollama",
                "model": self.model,
                "model_available": self.model in names,
                "installed_models": names,
            }
        except (requests.RequestException, ValueError) as exc:
            return {"ok": False, "provider": "ollama", "error": str(exc)}

    def generate(self, prompt: str, json_mode: bool = False) -> SimpleNamespace:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if json_mode:
            payload["format"] = "json"
        try:
            response = self.session.post(
                self.base_url + "/api/generate",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise OllamaError(f"Ollama generation failed: {exc}") from exc
        text = data.get("response") if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise OllamaError("Ollama returned an empty response.")
        return SimpleNamespace(text=text.strip())
