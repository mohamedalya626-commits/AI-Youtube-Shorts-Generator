"""Local workflow catalogue and durable ComfyUI job records.

Workflows are JSON API exports saved by the user from ComfyUI. Job records
persist prompt IDs so the Studio UI survives a Flask restart.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from modules.providers.comfyui import ComfyUIClient


class StudioValidationError(ValueError):
    pass


class StudioService:
    def __init__(self, data_dir: str | Path = "data/studio", client=None):
        self.data_dir = Path(data_dir)
        self.workflow_dir = self.data_dir / "workflows"
        self.workflow_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "studio.sqlite3"
        self.settings_path = self.data_dir / "settings.json"
        self.client = client or ComfyUIClient()
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    prompt_id TEXT PRIMARY KEY,
                    workflow_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_state TEXT NOT NULL DEFAULT 'queued'
                )
            """)

    @staticmethod
    def _slug(name: str) -> str:
        if not isinstance(name, str):
            raise StudioValidationError("Workflow name must be text.")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip()).strip("-_").lower()
        if not slug or len(slug) > 64:
            raise StudioValidationError("Use a workflow name of 1–64 letters or numbers.")
        return slug

    @staticmethod
    def validate_workflow(workflow: Any) -> dict[str, Any]:
        if not isinstance(workflow, dict) or not workflow:
            raise StudioValidationError("Workflow must be a non-empty JSON object.")
        if len(workflow) > 1000:
            raise StudioValidationError("Workflow has too many nodes (maximum 1000).")
        for node_id, node in workflow.items():
            if not isinstance(node, dict) or not isinstance(node.get("class_type"), str):
                raise StudioValidationError(
                    f"Node {node_id!r} is invalid; expected a ComfyUI API-format node."
                )
            inputs = node.get("inputs", {})
            if not isinstance(inputs, dict):
                raise StudioValidationError(f"Node {node_id!r} inputs must be an object.")
        return workflow

    def save_workflow(self, name: str, workflow: Any) -> dict[str, Any]:
        slug = self._slug(name)
        validated = self.validate_workflow(workflow)
        path = self.workflow_dir / f"{slug}.json"
        payload = json.dumps(validated, ensure_ascii=False, indent=2)
        if len(payload.encode("utf-8")) > 5 * 1024 * 1024:
            raise StudioValidationError("Workflow file exceeds 5 MB.")
        with self._lock:
            path.write_text(payload, encoding="utf-8")
        return {"id": slug, "name": name.strip(), "nodes": len(validated)}

    def list_workflows(self) -> list[dict[str, Any]]:
        result = []
        for path in sorted(self.workflow_dir.glob("*.json")):
            try:
                workflow = json.loads(path.read_text(encoding="utf-8"))
                result.append({"id": path.stem, "name": path.stem.replace("-", " ").title(),
                               "nodes": len(workflow)})
            except (OSError, ValueError):
                continue
        return result

    def get_workflow(self, workflow_id: str) -> dict[str, Any]:
        slug = self._slug(workflow_id)
        path = self.workflow_dir / f"{slug}.json"
        if not path.is_file():
            raise KeyError(slug)
        try:
            return self.validate_workflow(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:
            raise StudioValidationError(f"Saved workflow {slug!r} is unreadable.") from exc

    def workflow_details(self, workflow_id: str) -> dict[str, Any]:
        workflow = self.get_workflow(workflow_id)
        nodes = []
        prompt_candidates = []
        for node_id, node in workflow.items():
            class_type = str(node.get("class_type", ""))
            inputs = node.get("inputs", {})
            title = str((node.get("_meta") or {}).get("title", ""))
            detail = {
                "id": str(node_id),
                "class_type": class_type,
                "title": title,
                "inputs": list(inputs.keys()) if isinstance(inputs, dict) else [],
            }
            nodes.append(detail)
            if class_type in {"CLIPTextEncode", "CLIPTextEncodeSDXL", "TextEncodeQwenImageEditPlus"}:
                if isinstance(inputs, dict) and "text" in inputs:
                    prompt_candidates.append(detail)
        return {
            "id": self._slug(workflow_id),
            "nodes": nodes,
            "prompt_candidates": prompt_candidates,
        }

    def _read_settings(self) -> dict[str, Any]:
        try:
            settings = json.loads(self.settings_path.read_text(encoding="utf-8"))
            return settings if isinstance(settings, dict) else {}
        except (OSError, ValueError):
            return {}

    def scene_generation_settings(self) -> dict[str, Any]:
        settings = self._read_settings()
        return settings.get("scene_generation", {})

    def set_scene_generation(
        self, workflow_id: str, prompt_node_id: str, prompt_input: str = "text",
        prefer_ai: bool = False,
    ) -> dict[str, Any]:
        workflow = self.get_workflow(workflow_id)
        node_id = str(prompt_node_id)
        node = workflow.get(node_id)
        if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
            raise StudioValidationError("Selected prompt node does not exist in this workflow.")
        if prompt_input not in node["inputs"] or not isinstance(node["inputs"][prompt_input], str):
            raise StudioValidationError("Selected prompt input must be an existing text input.")
        settings = self._read_settings()
        settings["scene_generation"] = {
            "workflow_id": self._slug(workflow_id),
            "prompt_node_id": node_id,
            "prompt_input": prompt_input,
            "prefer_ai": bool(prefer_ai),
        }
        temporary = self.settings_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.settings_path)
        return settings["scene_generation"]

    def submit(self, workflow_id: str) -> dict[str, Any]:
        workflow = self.get_workflow(workflow_id)
        prompt_id = self.client.submit({"workflow": workflow})
        created = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO jobs(prompt_id, workflow_name, created_at, last_state) "
                "VALUES (?, ?, ?, ?)",
                (prompt_id, workflow_id, created, "queued"),
            )
        return {"prompt_id": prompt_id, "workflow_id": workflow_id,
                "created_at": created, "state": "queued"}

    def get_job(self, prompt_id: str) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE prompt_id = ?", (prompt_id,)).fetchone()
        if row is None:
            raise KeyError(prompt_id)
        status = dict(self.client.status(prompt_id))
        state = status.get("state", "unknown")
        with self._connect() as db:
            db.execute("UPDATE jobs SET last_state = ? WHERE prompt_id = ?",
                       (state, prompt_id))
        return {
            "prompt_id": prompt_id,
            "workflow_id": row["workflow_name"],
            "created_at": row["created_at"],
            **status,
            "outputs": self.client.outputs(prompt_id) if state == "completed" else [],
        }

    def list_jobs(self, limit: int = 30) -> list[dict[str, Any]]:
        limit = max(1, min(100, int(limit)))
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        jobs = []
        for row in rows:
            try:
                jobs.append(self.get_job(row["prompt_id"]))
            except Exception as exc:
                jobs.append({
                    "prompt_id": row["prompt_id"],
                    "workflow_id": row["workflow_name"],
                    "created_at": row["created_at"],
                    "state": "unavailable",
                    "error": str(exc),
                    "outputs": [],
                })
        return jobs

    def cancel(self, prompt_id: str) -> bool:
        with self._connect() as db:
            row = db.execute("SELECT prompt_id FROM jobs WHERE prompt_id = ?",
                             (prompt_id,)).fetchone()
        if row is None:
            raise KeyError(prompt_id)
        return bool(self.client.cancel(prompt_id))
