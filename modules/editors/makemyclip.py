"""Optional adapter for the local MakeMyClip deterministic timeline editor.

The editor is not a generative-video backend. It is an optional timeline and
FFmpeg editing surface. It is never downloaded or launched implicitly.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import shutil
import uuid
from pathlib import Path
from typing import Any


class MakeMyClipEditor:
    def __init__(self, workspace: str | Path | None = None, import_root: str | Path = "assets/final"):
        self.workspace = Path(workspace or os.getenv(
            "MAKEMYCLIP_WORKSPACE", "data/studio/editor-workspace"
        )).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.binary = os.getenv("MAKEMYCLIP_CLIP_BIN", "clip")
        self.import_root = Path(os.getenv("MAKEMYCLIP_IMPORT_ROOT", str(import_root))).resolve()

    def capabilities(self) -> dict[str, Any]:
        return {
            "provider": "makemyclip",
            "role": "deterministic-video-editor",
            "generative_video": False,
            "features": [
                "timeline", "trim", "split", "concat", "transitions",
                "captions", "silence-removal", "reframe", "audio", "undo-redo",
                "mp4-export", "final-cut-xml", "premiere-xml",
            ],
            "local": True,
            "requires_api_key": False,
        }

    def health(self) -> dict[str, Any]:
        executable = shutil.which(self.binary)
        if not executable:
            return {
                "ok": False,
                "installed": False,
                "provider": "makemyclip",
                "install": "Install Node.js 24+ and run: npm install -g @makemyclip/editor",
            }
        return {
            "ok": True,
            "installed": True,
            "provider": "makemyclip",
            "executable": executable,
            "workspace": str(self.workspace),
        }

    def doctor(self, timeout: int = 90) -> dict[str, Any]:
        health = self.health()
        if not health["installed"]:
            return health
        try:
            result = subprocess.run(
                [self.binary, "doctor", "--json"],
                cwd=str(self.workspace),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"ok": False, "provider": "makemyclip", "error": str(exc)}
        try:
            report = json.loads(result.stdout or "{}")
        except ValueError:
            report = {"raw_output": (result.stdout or result.stderr)[-4000:]}
        return {
            "ok": result.returncode == 0,
            "provider": "makemyclip",
            "returncode": result.returncode,
            "report": report,
        }

    def import_media(self, media_paths: list[str | Path]) -> dict[str, Any]:
        """Create a new MakeMyClip project and import approved final MP4 outputs."""
        health = self.health()
        if not health["installed"]:
            return health
        if not media_paths or len(media_paths) > 20:
            return {"ok": False, "provider": "makemyclip",
                    "error": "Choose between 1 and 20 rendered videos."}

        allowed_extensions = {".mp4", ".mov", ".m4v", ".webm"}
        sources = []
        for raw_path in media_paths:
            source = Path(raw_path).resolve()
            try:
                source.relative_to(self.import_root)
            except ValueError:
                return {"ok": False, "provider": "makemyclip",
                        "error": "Only files inside the configured final-output folder can be imported."}
            if not source.is_file() or source.suffix.lower() not in allowed_extensions:
                return {"ok": False, "provider": "makemyclip",
                        "error": f"Unsupported or missing video: {source.name}"}
            sources.append(source)

        project_dir = self.workspace / "projects" / ("project-" + uuid.uuid4().hex[:10])
        media_dir = project_dir / "media"
        media_dir.mkdir(parents=True, exist_ok=False)
        copied = []
        for source in sources:
            destination = media_dir / source.name
            shutil.copy2(source, destination)
            copied.append(destination)

        try:
            commands = [[self.binary, "timeline", "new"]]
            commands.extend(
                [self.binary, "timeline", "add-media", str(path.relative_to(project_dir))]
                for path in copied
            )
            for command in commands:
                result = subprocess.run(
                    command, cwd=str(project_dir), capture_output=True,
                    text=True, timeout=180, check=False,
                    env={**os.environ, "MAKEMYCLIP_WORKSPACE": str(project_dir)},
                )
                if result.returncode != 0:
                    return {
                        "ok": False, "provider": "makemyclip",
                        "error": (result.stderr or result.stdout or "MakeMyClip import failed")[-4000:],
                        "workspace": str(project_dir),
                    }
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"ok": False, "provider": "makemyclip", "error": str(exc),
                    "workspace": str(project_dir)}

        self.workspace = project_dir
        return {
            "ok": True,
            "provider": "makemyclip",
            "workspace": str(project_dir),
            "imported": [path.name for path in copied],
            "count": len(copied),
        }

    def start_ui(self) -> dict[str, Any]:
        health = self.health()
        if not health["installed"]:
            return health
        try:
            process = subprocess.Popen(
                [self.binary, "ui"],
                cwd=str(self.workspace),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env={**os.environ, "MAKEMYCLIP_WORKSPACE": str(self.workspace)},
                shell=False,
            )
        except OSError as exc:
            return {"ok": False, "provider": "makemyclip", "error": str(exc)}
        return {
            "ok": True,
            "provider": "makemyclip",
            "pid": process.pid,
            "url": os.getenv("MAKEMYCLIP_EDITOR_URL", "http://127.0.0.1:5573"),
            "workspace": str(self.workspace),
        }
