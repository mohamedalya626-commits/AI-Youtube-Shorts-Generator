"""Core primitives for the multi-genre series production platform."""

from .core import (
    ApprovalSession,
    CharacterBrief,
    SeriesBible,
    build_character_prompt,
)

__all__ = [
    "ApprovalSession",
    "CharacterBrief",
    "SeriesBible",
    "build_character_prompt",
]
