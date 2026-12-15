"""Persistent character registry for multi-episode 3D productions.

The registry stores stable character identity and asset references separately from
shot/render jobs. It deliberately never regenerates or overwrites a character asset.
"""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


class CharacterLibraryError(ValueError):
    """Raised when a character profile or cast reference is invalid."""


class CharacterLibrary:
    def __init__(self, project_root: str | Path):
        self.root = Path(project_root).resolve()
        self.characters_dir = self.root / "characters"
        self.index_path = self.characters_dir / "library.json"

    def _read(self) -> dict[str, Any]:
        if not self.index_path.exists():
            return {"schema_version": 1, "characters": {}}
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CharacterLibraryError(f"Cannot read character library: {exc}") from exc
        if data.get("schema_version") != 1 or not isinstance(data.get("characters"), dict):
            raise CharacterLibraryError("Unsupported or malformed character library index.")
        return data

    @staticmethod
    def _validate(profile: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(profile, dict):
            raise CharacterLibraryError("Character profile must be a JSON object.")
        character_id = str(profile.get("id", "")).strip()
        if not _ID_RE.fullmatch(character_id):
            raise CharacterLibraryError("id must be a stable lowercase slug (2–64 characters).")
        if not str(profile.get("name", "")).strip():
            raise CharacterLibraryError("Character name is required.")
        identity = profile.get("identity")
        if not isinstance(identity, dict) or not str(identity.get("appearance_prompt", "")).strip():
            raise CharacterLibraryError("identity.appearance_prompt is required to preserve visual identity.")
        assets = profile.get("assets", {})
        if not isinstance(assets, dict):
            raise CharacterLibraryError("assets must be an object.")
        for key in ("model", "profile"):
            value = assets.get(key)
            if value is not None:
                path = Path(str(value))
                if path.is_absolute() or ".." in path.parts:
                    raise CharacterLibraryError(f"assets.{key} must be a safe project-relative path.")
        animations = profile.get("animations", {})
        if not isinstance(animations, dict) or any(
            not isinstance(k, str) or not isinstance(v, str) for k, v in animations.items()
        ):
            raise CharacterLibraryError("animations must map logical names to action names.")
        clean = dict(profile)
        clean["id"] = character_id
        clean["name"] = str(profile["name"]).strip()
        clean.setdefault("aliases", [])
        clean.setdefault("identity", {})
        clean.setdefault("assets", {})
        clean.setdefault("rig", {})
        clean.setdefault("animations", {})
        clean.setdefault("voice", {})
        clean.setdefault("metadata", {})
        return clean

    def register(self, profile: dict[str, Any], *, replace: bool = False) -> dict[str, Any]:
        clean = self._validate(profile)
        data = self._read()
        character_id = clean["id"]
        if character_id in data["characters"] and not replace:
            raise CharacterLibraryError(
                f"Character '{character_id}' already exists; use update() to change its profile."
            )
        data["characters"][character_id] = clean
        self._write(data)
        return clean

    def update(self, character_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        data = self._read()
        if character_id not in data["characters"]:
            raise CharacterLibraryError(f"Unknown character: {character_id}")
        merged = dict(data["characters"][character_id])
        merged.update(changes)
        merged["id"] = character_id
        clean = self._validate(merged)
        data["characters"][character_id] = clean
        self._write(data)
        return clean

    def get(self, character_id: str) -> dict[str, Any]:
        try:
            return self._read()["characters"][character_id]
        except KeyError as exc:
            raise CharacterLibraryError(f"Unknown character: {character_id}") from exc

    def list(self) -> list[dict[str, Any]]:
        records = self._read()["characters"]
        return [records[key] for key in sorted(records)]

    def resolve_cast(self, character_ids: list[str]) -> list[dict[str, Any]]:
        if len(character_ids) != len(set(character_ids)):
            raise CharacterLibraryError("A cast list cannot contain duplicate character IDs.")
        return [self.get(character_id) for character_id in character_ids]

    def asset_status(self, character_id: str) -> dict[str, bool]:
        profile = self.get(character_id)
        assets = profile.get("assets", {})
        result = {}
        for key in ("model", "profile"):
            value = assets.get(key)
            result[key] = bool(value and (self.root / value).is_file())
        return result

    def _write(self, data: dict[str, Any]) -> None:
        self.characters_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=self.characters_dir, delete=False
        ) as handle:
            handle.write(payload)
            temporary = Path(handle.name)
        temporary.replace(self.index_path)
