"""Протокол запусків і виходів маркерів."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


class Phase(StrEnum):
    START = "запуск"
    FINISH = "вихід"


@dataclass(frozen=True)
class TraceEvent:
    time: float
    phase: Phase
    owner: str
    transition: str


TraceHook = Callable[[TraceEvent], None]
