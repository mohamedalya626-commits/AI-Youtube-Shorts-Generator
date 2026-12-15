"""Genre-aware series planning and mandatory character approval.

This module deliberately contains no generator calls. The caller must obtain
three sequential approvals before invoking Ara3D or another 3D provider.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


SUPPORTED_GENRES = {
    "modern", "historical", "fantasy", "science_fiction",
    "action", "overpowered", "mixed",
}


class SeriesValidationError(ValueError):
    """Raised when a series or character brief is incomplete."""


@dataclass(frozen=True)
class SeriesBible:
    title: str
    genre: str
    subgenre: str = ""
    tone: str = ""
    visual_style: str = ""
    time_period: str = ""
    location: str = ""
    world_rules: tuple[str, ...] = ()
    power_rules: tuple[str, ...] = ()

    def validate(self) -> None:
        if not self.title.strip():
            raise SeriesValidationError("Series title is required.")
        if self.genre not in SUPPORTED_GENRES:
            raise SeriesValidationError(
                f"Unsupported genre '{self.genre}'. Choose one of: "
                + ", ".join(sorted(SUPPORTED_GENRES))
            )
        if self.genre == "mixed" and not self.subgenre.strip():
            raise SeriesValidationError(
                "For a mixed-genre series, describe the genre combination in subgenre."
            )


@dataclass(frozen=True)
class CharacterBrief:
    character_id: str
    name: str
    role: str
    description: str
    appearance: str
    personality: str = ""
    abilities: tuple[str, ...] = ()
    equipment: tuple[str, ...] = ()
    scenario_context: str = ""

    def validate(self) -> None:
        required = {
            "character_id": self.character_id,
            "name": self.name,
            "role": self.role,
            "description": self.description,
            "appearance": self.appearance,
            "scenario_context": self.scenario_context,
        }
        missing = [key for key, value in required.items() if not str(value).strip()]
        if missing:
            raise SeriesValidationError(
                "Missing required character fields: " + ", ".join(missing)
            )


def _bullet(items: tuple[str, ...]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "- Not specified"


def build_character_prompt(series: SeriesBible, character: CharacterBrief) -> str:
    """Build a reviewable prompt from canon; never silently invent a genre."""
    series.validate()
    character.validate()

    parts = [
        f"SERIES: {series.title}",
        f"GENRE: {series.genre}",
        f"SUBGENRE: {series.subgenre or 'Not specified'}",
        f"TONE: {series.tone or 'Not specified'}",
        f"VISUAL STYLE: {series.visual_style or 'Not specified'}",
        f"TIME PERIOD: {series.time_period or 'Not specified'}",
        f"LOCATION: {series.location or 'Not specified'}",
        "WORLD RULES:\n" + _bullet(series.world_rules),
        "POWER SYSTEM RULES:\n" + _bullet(series.power_rules),
        f"CHARACTER ID: {character.character_id}",
        f"NAME: {character.name}",
        f"STORY ROLE: {character.role}",
        f"DESCRIPTION: {character.description}",
        f"APPROVED APPEARANCE TARGET: {character.appearance}",
        f"PERSONALITY: {character.personality or 'Not specified'}",
        "ABILITIES:\n" + _bullet(character.abilities),
        "EQUIPMENT:\n" + _bullet(character.equipment),
        f"SCENARIO CONTEXT: {character.scenario_context}",
        "CONSTRAINTS: Follow the selected series genre, setting and canon exactly. "
        "Do not add unrequested costumes, powers, weapons, era-specific props, "
        "or visual styles. Preserve this character's identity across future shots.",
    ]
    return "\n\n".join(parts)


APPROVAL_QUESTIONS = (
    "Does this description match the scenario, world, genre, time period, and script?",
    "Is this character suitable for the intended story role, including appearance, "
    "personality, abilities, and equipment?",
    "Is this the final approved version? To authorize 3D generation, reply exactly: OK.",
)


@dataclass
class ApprovalSession:
    """Sequential three-stage approval state; no implicit or inferred consent."""

    prompt: str
    stage: int = 0
    approved: list[bool] = field(default_factory=list)
    authorized: bool = False
    cancelled: bool = False

    @property
    def question(self) -> str | None:
        if self.cancelled or self.authorized or self.stage >= len(APPROVAL_QUESTIONS):
            return None
        return APPROVAL_QUESTIONS[self.stage]

    @property
    def can_generate(self) -> bool:
        return self.authorized and not self.cancelled and self.stage == 3

    def answer(self, reply: str) -> str | None:
        if self.cancelled or self.authorized:
            raise RuntimeError("This approval session is already closed.")
        answer = (reply or "").strip()
        if not answer:
            raise ValueError("An explicit answer is required.")
        if answer.lower() in {"no", "reject", "cancel"}:
            self.cancelled = True
            return None
        if self.stage == 2:
            if answer != "OK":
                raise ValueError("Final authorization requires the exact reply: OK.")
            self.approved.append(True)
            self.stage = 3
            self.authorized = True
            return None
        if answer.lower() not in {"yes", "y", "approve", "approved"}:
            raise ValueError("Reply yes to approve, or no to stop and revise.")
        self.approved.append(True)
        self.stage += 1
        return self.question

    def replace_prompt(self, revised_prompt: str) -> None:
        if not revised_prompt.strip():
            raise ValueError("A revised prompt cannot be empty.")
        self.prompt = revised_prompt
        self.stage = 0
        self.approved.clear()
        self.authorized = False
        self.cancelled = False
