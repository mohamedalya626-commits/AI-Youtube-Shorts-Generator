"""ComfyUI HTTP API adapter.

This adapter submits saved API-format workflows to a user-controlled ComfyUI
server. It never downloads models or starts a paid third-party generation.
"""
from __future__ import annotations

import os
import time
import uuid
from typing import Any, Mapping
from urllib.parse import urljoin

import requests


class ComfyUIError(RuntimeError):
    """Raised when ComfyUI cannot accept or report a workflow."""


class ComfyUIClient:
    """Thin, testable client for ComfyUI's prompt, queue and history APIs."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 30.0,
        session: requests.Session | None = None,
        client_id: str | None = None,
    ) -> None:
        self.base_url = (base_url or os.getenv(
            "COMFYUI_URL", "http://127.0.0.1:8188"
        )).rstrip("/") + "/"
        self.timeout = timeout
        self.session = session or requests.Session()
        self.client_id = client_id or str(uuid.uuid4())

    def _url(self, path: str) -> str:
        return urljoin(self.base_url, path.lstrip("/"))

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self.session.request(
                method, self._url(path), timeout=self.timeout, **kwargs
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ComfyUIError(f"ComfyUI {method} {path} failed: {exc}") from exc
        try:
            return response.json()
        except ValueError as exc:
            raise ComfyUIError(
                f"ComfyUI {method} {path} returned invalid JSON"
            ) from exc

    def capabilities(self) -> Mapping[str, Any]:
        return {
            "provider": "comfyui",
            "media": ["image", "video", "audio"],
            "modes": ["text-to-image", "image-edit", "text-to-video",
                      "image-to-video", "video-to-video", "workflow"],
            "self_hosted": True,
            "requires_workflow": True,
            "model_limits": "Defined by the selected workflow and installed models.",
        }

    def estimate(self, request: Mapping[str, Any]) -> Mapping[str, Any]:
        """Return honest estimates without inventing GPU time or cloud charges."""
        return {
            "provider": "comfyui",
            "execution": "self-hosted",
            "external_generation_cost": 0,
            "estimated_duration_seconds": None,
            "gpu_memory_requirement": "workflow/model-specific",
            "storage_requirement": "depends on output resolution, frames and codec",
            "note": "No vendor credits are charged; GPU time, storage and electricity are still real costs.",
        }

    def health(self) -> Mapping[str, Any]:
        try:
            stats = self._request("GET", "/system_stats")
            return {"ok": True, "provider": "comfyui", "system": stats}
        except ComfyUIError as exc:
            return {"ok": False, "provider": "comfyui", "error": str(exc)}

    def submit(self, request: Mapping[str, Any]) -> str:
        workflow = request.get("workflow")
        if not isinstance(workflow, Mapping) or not workflow:
            raise ValueError("request.workflow must be a non-empty API workflow object")
        payload = {"prompt": dict(workflow), "client_id": self.client_id}
        if request.get("extra_data") is not None:
            payload["extra_data"] = request["extra_data"]
        result = self._request("POST", "/prompt", json=payload)
        prompt_id = result.get("prompt_id") if isinstance(result, dict) else None
        if not prompt_id:
            detail = result.get("error", result) if isinstance(result, dict) else result
            raise ComfyUIError(f"ComfyUI did not return a prompt_id: {detail}")
        return str(prompt_id)

    def upload_image(self, filename: str, content: bytes, overwrite: bool = False) -> Mapping[str, Any]:
        """Upload an image to ComfyUI's input directory for image-to-video workflows."""
        from pathlib import PurePath

        safe_name = PurePath(str(filename).replace("\\", "/")).name
        suffix = PurePath(safe_name).suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("Only PNG, JPEG and WebP images are supported.")
        if not isinstance(content, bytes) or not content:
            raise ValueError("Image content is empty.")
        if len(content) > 50 * 1024 * 1024:
            raise ValueError("Image exceeds the 50 MB upload limit.")
        try:
            response = self.session.request(
                "POST",
                self._url("/upload/image"),
                files={"image": (safe_name, content)},
                data={"overwrite": "true" if overwrite else "false"},
                timeout=max(self.timeout, 120.0),
            )
            response.raise_for_status()
            result = response.json()
        except requests.RequestException as exc:
            raise ComfyUIError(f"ComfyUI image upload failed: {exc}") from exc
        except ValueError as exc:
            raise ComfyUIError("ComfyUI image upload returned invalid JSON") from exc
        if not isinstance(result, dict) or not result.get("name"):
            raise ComfyUIError(f"ComfyUI image upload returned an invalid result: {result}")
        return {
            "name": result["name"],
            "subfolder": result.get("subfolder", ""),
            "type": result.get("type", "input"),
        }

    def _history_entry(self, job_id: str) -> Mapping[str, Any] | None:
        history = self._request("GET", f"/history/{job_id}")
        if not isinstance(history, dict):
            return None
        entry = history.get(job_id)
        return entry if isinstance(entry, Mapping) else None

    def status(self, job_id: str) -> Mapping[str, Any]:
        entry = self._history_entry(job_id)
        if entry is not None:
            raw_status = entry.get("status") or {}
            status_str = raw_status.get("status_str", "unknown")
            completed = bool(raw_status.get("completed", False))
            if completed and status_str in ("success", "completed"):
                state = "completed"
            elif status_str in ("error", "failed"):
                state = "failed"
            else:
                state = "running"
            return {
                "job_id": job_id,
                "state": state,
                "completed": completed,
                "status": raw_status,
                "has_outputs": bool(entry.get("outputs")),
            }

        queue = self._request("GET", "/queue")
        if isinstance(queue, dict):
            for key, state in (("queue_running", "running"),
                               ("queue_pending", "queued")):
                for item in queue.get(key, []) or []:
                    # ComfyUI queue items store the prompt id at index 1.
                    if isinstance(item, (list, tuple)) and len(item) > 1:
                        if str(item[1]) == str(job_id):
                            return {"job_id": job_id, "state": state,
                                    "completed": False, "has_outputs": False}
        return {"job_id": job_id, "state": "unknown",
                "completed": False, "has_outputs": False}

    def cancel(self, job_id: str) -> bool:
        """Remove a queued prompt; deliberately avoids global /interrupt."""
        result = self._request("POST", "/queue", json={"delete": [str(job_id)]})
        if isinstance(result, dict):
            deleted = result.get("deleted")
            if isinstance(deleted, list):
                return str(job_id) in {str(item) for item in deleted}
            if isinstance(deleted, int):
                return deleted > 0
        return bool(result)

    def wait_for_completion(
        self, job_id: str, timeout: float = 900.0, poll_interval: float = 2.0
    ) -> Mapping[str, Any]:
        """Poll one prompt until it completes or a bounded timeout is reached."""
        deadline = time.monotonic() + max(1.0, float(timeout))
        while time.monotonic() < deadline:
            state = self.status(job_id)
            if state.get("state") == "completed":
                return state
            if state.get("state") == "failed":
                raise ComfyUIError(f"ComfyUI workflow {job_id} failed: {state.get('status')}")
            time.sleep(max(0.2, float(poll_interval)))
        raise TimeoutError(f"ComfyUI workflow {job_id} exceeded {timeout:.0f} seconds.")

    def download_output(
        self, output: Mapping[str, Any], destination: str, max_bytes: int = 1024 * 1024 * 1024
    ) -> str:
        """Safely copy one ComfyUI output into a caller-managed local workspace."""
        from pathlib import Path, PurePosixPath

        filename = str(output.get("filename", ""))
        if not filename or Path(filename).name != filename or "/" in filename or "\\" in filename:
            raise ValueError("Output filename must be a plain filename.")
        subfolder = str(output.get("subfolder", "")).replace("\\", "/")
        parts = PurePosixPath(subfolder).parts
        if subfolder.startswith("/") or any(part in ("..", ".") for part in parts):
            raise ValueError("Output subfolder is not a safe relative path.")
        output_type = str(output.get("type", "output"))
        if output_type not in {"output", "temp"}:
            raise ValueError("Only ComfyUI output/temp files can be downloaded.")
        destination_path = Path(destination)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination_path.with_suffix(destination_path.suffix + ".part")
        try:
            response = self.session.get(
                self._url("/view"),
                params={"filename": filename, "subfolder": subfolder, "type": output_type},
                timeout=(10, 120),
                stream=True,
            )
            response.raise_for_status()
            declared_size = response.headers.get("Content-Length")
            if declared_size and int(declared_size) > max_bytes:
                raise ComfyUIError("ComfyUI output exceeds the configured download limit.")
            total = 0
            with open(temporary, "wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise ComfyUIError("ComfyUI output exceeded the configured download limit.")
                    handle.write(chunk)
            if total == 0:
                raise ComfyUIError("ComfyUI returned an empty output file.")
            os.replace(temporary, destination_path)
            return str(destination_path)
        except (requests.RequestException, OSError, ValueError) as exc:
            if temporary.exists():
                temporary.unlink()
            if isinstance(exc, ComfyUIError):
                raise
            raise ComfyUIError(f"Could not download ComfyUI output: {exc}") from exc
        finally:
            try:
                response.close()
            except UnboundLocalError:
                pass

    def outputs(self, job_id: str) -> list[Mapping[str, Any]]:
        entry = self._history_entry(job_id)
        if entry is None:
            return []
        found: list[Mapping[str, Any]] = []
        outputs = entry.get("outputs") or {}
        if not isinstance(outputs, Mapping):
            return found
        for node_id, node_output in outputs.items():
            if not isinstance(node_output, Mapping):
                continue
            for key, media_type in (("images", "image"), ("gifs", "video"),
                                    ("videos", "video"), ("audio", "audio")):
                items = node_output.get(key) or []
                if isinstance(items, Mapping):
                    items = [items]
                for item in items:
                    if isinstance(item, Mapping) and item.get("filename"):
                        found.append({
                            "node_id": str(node_id),
                            "media_type": media_type,
                            "filename": item["filename"],
                            "subfolder": item.get("subfolder", ""),
                            "type": item.get("type", "output"),
                        })
        return found
