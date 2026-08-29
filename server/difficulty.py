"""Difficulty tiers for secret-word selection."""

from __future__ import annotations

from enum import Enum


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


DIFFICULTY_ORDER = [Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD]

DIFFICULTY_META = {
    Difficulty.EASY: {
        "label": "Easy",
        "description": "Everyday words like apple, music, or ocean.",
        "common_limit": 3500,
        "min_len": 4,
        "max_len": 10,
        "common_hints_only": True,
    },
    Difficulty.MEDIUM: {
        "label": "Medium",
        "description": "Broader vocabulary — still familiar, but trickier.",
        "common_limit": 10000,
        "min_len": 4,
        "max_len": 12,
        "common_hints_only": True,
    },
    Difficulty.HARD: {
        "label": "Hard",
        "description": "Any word in the dictionary, including obscure ones.",
        "common_limit": None,
        "min_len": 3,
        "max_len": 20,
        "common_hints_only": False,
    },
}


def parse_difficulty(value: str | None) -> Difficulty:
    if value is None:
        return Difficulty.EASY
    try:
        return Difficulty(value.lower())
    except ValueError as exc:
        raise ValueError("INVALID_DIFFICULTY") from exc
