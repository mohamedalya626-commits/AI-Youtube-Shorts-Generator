"""Optional adapter for the local MakeMyClip deterministic timeline editor.

The editor is not a generative-video backend. It is an optional timeline and
FFmpeg editing surface. It is never downloaded or launched implicitly.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


class MakeMyClipEditor:
    def __init__(self, workspace: str | Path | None = None):
        self.workspace = Path(workspace or os.getenv(
            "MAKEMYCLIP_WORKSPACE", "data/studio/editor-workspace"
        )).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.binary = os.getenv("MAKEMYCLIP_CLIP_BIN", "clip")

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
            report = __import__("json").loads(result.stdout or "{}")
        except ValueError:
            report = {"raw_output": (result.stdout or result.stderr)[-4000:]}
        return {
            "ok": result.returncode == 0,
            "provider": "makemyclip",
            "returncode": result.returncode,
            "report": report,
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
