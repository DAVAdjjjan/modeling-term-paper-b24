"""Вихідні характеристики мережі за вікно спостереження."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class SystemResult:
    channels: float
    arrivals: int
    refusals: int
    processed: int
    blocked_attempts: int
    mean_queue: float
    max_queue: float
    mean_busy: float
    mean_blocked: float
    mean_wait: float

    @property
    def mean_inside(self) -> float:
        return self.mean_queue + self.mean_busy + self.mean_blocked

    @property
    def refusal_probability(self) -> float:
        return self.refusals / self.arrivals if self.arrivals else 0.0

    @property
    def utilization(self) -> float:
        return self._per_channel(self.mean_busy)

    @property
    def blocked_share(self) -> float:
        return self._per_channel(self.mean_blocked)

    def _per_channel(self, value: float) -> float:
        return math.nan if math.isinf(self.channels) else value / self.channels


@dataclass(frozen=True)
class SourceResult:
    generated: int
    blocked_attempts: int
    blocked_share: float


@dataclass(frozen=True)
class NetworkResult:
    duration: float
    systems: dict[str, SystemResult]
    sources: dict[str, SourceResult]
    exited: int
    refused: int
    mean_inside: float

    @property
    def throughput(self) -> float:
        return self.exited / self.duration if self.duration > 0 else math.nan

    @property
    def mean_time_inside(self) -> float:
        """Сумарний час перебування запитів, поділений на кількість тих, що вийшли."""
        if not self.exited:
            return math.nan
        return self.mean_inside * self.duration / self.exited

    @property
    def refusal_probability(self) -> float:
        departed = self.exited + self.refused
        return self.refused / departed if departed else 0.0
