"""Елементи стохастичної мережі Петрі (таблиця 3.2 посібника)."""

from __future__ import annotations

import heapq
import math
from collections.abc import Sequence
from dataclasses import dataclass
from random import Random
from typing import Protocol

from petri.accumulators import TimeWeighted
from petri.distributions import Delay


class Place:
    __slots__ = ("deposited", "marking", "name", "tokens")

    def __init__(self, name: str, tokens: int = 0) -> None:
        self.name = name
        self.tokens = tokens
        self.marking = TimeWeighted(tokens)
        self.deposited = 0

    def put(self, time: float, count: int) -> None:
        self.tokens += count
        self.deposited += count
        self.marking.update(time, self.tokens)

    def take(self, time: float, count: int) -> None:
        self.tokens -= count
        self.marking.update(time, self.tokens)

    def reset_statistics(self, time: float) -> None:
        self.marking.reset(time)
        self.deposited = 0

    def __repr__(self) -> str:
        return f"Place({self.name!r}, {self.tokens})"


@dataclass(frozen=True)
class Arc:
    place: Place
    weight: int = 1


class Guard(Protocol):
    """Умова запуску, що залежить від інших Петрі-об'єктів і часу."""

    @property
    def places(self) -> Sequence[Place]:
        """Позиції, від маркірування яких залежить умова."""
        ...

    @property
    def time_points(self) -> Sequence[float]:
        """Числа, з якими умова порівнює час."""
        ...

    def allows(self, time: float) -> bool: ...


class Transition:
    """Багатоканальний перехід: кожен запуск займає окремий канал."""

    def __init__(
        self,
        name: str,
        delay: Delay,
        *,
        inputs: Sequence[Arc] = (),
        outputs: Sequence[Arc] = (),
        priority: int = 0,
        probability: float = 1.0,
        guard: Guard | None = None,
        first_delay: float | None = None,
    ) -> None:
        if not probability > 0:  # так відсіюється й nan
            raise ValueError(f"{name}: ймовірність запуску має бути > 0")
        if len({arc.place for arc in inputs}) < len(inputs):
            raise ValueError(f"{name}: дві вхідні дуги від однієї позиції")
        self.name = name
        self.delay = delay
        self.inputs = tuple(inputs)
        self.outputs = tuple(outputs)
        self.priority = priority
        self.probability = probability
        self.guard = guard
        self.first_delay = first_delay
        self.started = 0
        self.busy_channels = TimeWeighted()
        self.exit_times: list[float] = []

    def enabled(self, time: float) -> bool:
        for arc in self.inputs:
            if arc.place.tokens < arc.weight:
                return False
        return self.guard is None or self.guard.allows(time)

    def next_exit(self) -> float:
        return self.exit_times[0] if self.exit_times else math.inf

    def start(self, time: float, rng: Random) -> float:
        """Займає канал і повертає момент виходу з нього."""
        exit_time = time + self._next_delay(rng)
        heapq.heappush(self.exit_times, exit_time)
        self.busy_channels.add(time, 1)
        self.started += 1
        return exit_time

    def finish(self, time: float) -> None:
        heapq.heappop(self.exit_times)
        self.busy_channels.add(time, -1)

    def reset_statistics(self, time: float) -> None:
        self.busy_channels.reset(time)
        self.started = 0

    def _next_delay(self, rng: Random) -> float:
        if self.first_delay is None:
            return self.delay.sample(rng)
        delay = self.first_delay
        self.first_delay = None  # задано лише для першого запуску
        return delay

    def __repr__(self) -> str:
        return f"Transition({self.name!r})"
