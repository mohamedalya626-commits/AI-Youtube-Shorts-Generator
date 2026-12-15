"""Persistent project and character records for the series studio."""
from __future__ import annotations

import json
import re
import threading
import uuid
from pathlib import Path
from typing import Any

from .core import CharacterBrief, SeriesBible, build_character_prompt


class SeriesProjectService:
    def __init__(self, data_dir: str | Path = "data/series"):
        self.data_dir = Path(data_dir)
        self.projects_dir = self.data_dir / "projects"
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    @staticmethod
    def _clean_text(value: Any, label: str, limit: int = 5000) -> str:
        if not isinstance(value, str):
            raise ValueError(f"{label} must be text.")
        value = value.strip()
        if not value:
            raise ValueError(f"{label} is required.")
        if len(value) > limit:
            raise ValueError(f"{label} exceeds {limit} characters.")
        return value

    @staticmethod
    def _items(value: Any, label: str) -> tuple[str, ...]:
        if value in (None, ""):
            return ()
        if isinstance(value, str):
            values = [part.strip() for part in value.splitlines() if part.strip()]
        elif isinstance(value, list) and all(isinstance(x, str) for x in value):
            values = [x.strip() for x in value if x.strip()]
        else:
            raise ValueError(f"{label} must be text or a list of text values.")
        if len(values) > 30 or any(len(x) > 500 for x in values):
            raise ValueError(f"{label} is too long.")
        return tuple(values)

    def _path(self, project_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", str(project_id)):
            raise KeyError(project_id)
        return self.projects_dir / f"{project_id}.json"

    def _read(self, project_id: str) -> dict[str, Any]:
        path = self._path(project_id)
        if not path.is_file():
            raise KeyError(project_id)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("Project record is unreadable.") from exc
        if not isinstance(data, dict):
            raise ValueError("Project record is invalid.")
        return data

    def _write(self, data: dict[str, Any]) -> None:
        path = self._path(data["id"])
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def create_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError("Project data must be an object.")
        bible = SeriesBible(
            title=self._clean_text(payload.get("title"), "Series title", 120),
            genre=self._clean_text(payload.get("genre"), "Genre", 40),
            subgenre=str(payload.get("subgenre") or "").strip()[:200],
            tone=str(payload.get("tone") or "").strip()[:200],
            visual_style=str(payload.get("visual_style") or "").strip()[:300],
            time_period=str(payload.get("time_period") or "").strip()[:200],
            location=str(payload.get("location") or "").strip()[:200],
            world_rules=self._items(payload.get("world_rules"), "World rules"),
            power_rules=self._items(payload.get("power_rules"), "Power rules"),
        )
        bible.validate()
        record = {
            "id": uuid.uuid4().hex,
            "title": bible.title,
            "genre": bible.genre,
            "subgenre": bible.subgenre,
            "tone": bible.tone,
            "visual_style": bible.visual_style,
            "time_period": bible.time_period,
            "location": bible.location,
            "world_rules": list(bible.world_rules),
            "power_rules": list(bible.power_rules),
            "characters": [],
        }
        with self._lock:
            self._write(record)
        return record

    def list_projects(self) -> list[dict[str, Any]]:
        projects = []
        for path in self.projects_dir.glob("*.json"):
            try:
                item = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(item, dict) and item.get("id"):
                    projects.append({
                        "id": item["id"], "title": item.get("title", "Untitled"),
                        "genre": item.get("genre", ""), "character_count": len(item.get("characters", [])),
                    })
            except (OSError, ValueError):
                continue
        return sorted(projects, key=lambda item: item["title"].casefold())

    def get_project(self, project_id: str) -> dict[str, Any]:
        with self._lock:
            return self._read(project_id)

    def add_character(self, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError("Character data must be an object.")
        character = CharacterBrief(
            character_id=uuid.uuid4().hex,
            name=self._clean_text(payload.get("name"), "Character name", 120),
            role=self._clean_text(payload.get("role"), "Story role", 200),
            description=self._clean_text(payload.get("description"), "Description", 3000),
            appearance=self._clean_text(payload.get("appearance"), "Appearance", 3000),
            personality=str(payload.get("personality") or "").strip()[:1500],
            abilities=self._items(payload.get("abilities"), "Abilities"),
            equipment=self._items(payload.get("equipment"), "Equipment"),
            scenario_context=self._clean_text(payload.get("scenario_context"), "Scenario context", 3000),
        )
        character.validate()
        with self._lock:
            project = self._read(project_id)
            item = {
                "id": character.character_id, "name": character.name,
                "role": character.role, "description": character.description,
                "appearance": character.appearance, "personality": character.personality,
                "abilities": list(character.abilities), "equipment": list(character.equipment),
                "scenario_context": character.scenario_context,
            }
            project.setdefault("characters", []).append(item)
            self._write(project)
        return item

    def build_prompt(self, project_id: str, character_id: str) -> str:
        project = self.get_project(project_id)
        character_data = next(
            (item for item in project.get("characters", []) if item.get("id") == character_id),
            None,
        )
        if character_data is None:
            raise KeyError(character_id)
        bible = SeriesBible(
            title=project["title"], genre=project["genre"],
            subgenre=project.get("subgenre", ""), tone=project.get("tone", ""),
            visual_style=project.get("visual_style", ""),
            time_period=project.get("time_period", ""), location=project.get("location", ""),
            world_rules=tuple(project.get("world_rules", [])),
            power_rules=tuple(project.get("power_rules", [])),
        )
        character = CharacterBrief(
            character_id=character_data["id"], name=character_data["name"],
            role=character_data["role"], description=character_data["description"],
            appearance=character_data["appearance"],
            personality=character_data.get("personality", ""),
            abilities=tuple(character_data.get("abilities", [])),
            equipment=tuple(character_data.get("equipment", [])),
            scenario_context=character_data["scenario_context"],
        )
        return build_character_prompt(bible, character)
