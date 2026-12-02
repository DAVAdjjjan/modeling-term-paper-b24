"""Опис мережі масового обслуговування; стану імітації не містить."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property

from petri.distributions import Delay
from qnet.conditions import Condition

EXIT = "out"
"""Ціль маршруту, що виводить запит із мережі."""

DEFAULT_TIME_UNIT = "од. часу"


class NetworkError(ValueError):
    """Опис мережі суперечливий або неповний."""


@dataclass(frozen=True)
class Route:
    target: str
    probability: float | None = None
    priority: int | None = None
    blocked_if: Condition | None = None


@dataclass(frozen=True)
class Source:
    """Якщо ``first_arrival`` не задано, перший інтервал теж випадковий."""

    name: str
    interval: Delay
    routes: Sequence[Route]
    first_arrival: float | None = None

    def __post_init__(self) -> None:
        if self.first_arrival is not None and not self.first_arrival >= 0:
            raise NetworkError(f"{self.name}: момент першого надходження має бути ≥ 0")
        if not self.interval.mean > 0:
            raise NetworkError(
                f"{self.name}: середній інтервал між надходженнями має бути > 0"
            )
        _check_routes(self.routes, self.name)


@dataclass(frozen=True)
class ServiceSystem:
    name: str
    service: Delay
    routes: Sequence[Route]
    channels: float = 1
    capacity: float = math.inf

    def __post_init__(self) -> None:
        if not _is_count(self.channels, minimum=1):
            raise NetworkError(f"{self.name}: кількість пристроїв — ціле ≥ 1 або inf")
        if not _is_count(self.capacity, minimum=0):
            raise NetworkError(
                f"{self.name}: кількість місць у черзі — ціле ≥ 0 або inf"
            )
        if math.isinf(self.channels) and math.isfinite(self.capacity):
            raise NetworkError(
                f"{self.name}: за необмеженої кількості пристроїв черги немає"
            )
        _check_routes(self.routes, self.name)


@dataclass(frozen=True)
class Network:
    name: str
    sources: tuple[Source, ...]
    systems: tuple[ServiceSystem, ...]
    time_unit: str = DEFAULT_TIME_UNIT

    def __post_init__(self) -> None:
        if not self.sources:
            raise NetworkError("мережа повинна мати хоча б одне надходження ззовні")
        self._check_names()
        for element in self.elements():
            for route in element.routes:
                self._check_target(element.name, route)
                self._check_condition(element.name, route)

    @cached_property
    def _by_name(self) -> dict[str, ServiceSystem]:
        return {system.name: system for system in self.systems}

    def system(self, name: str) -> ServiceSystem:
        return self._by_name[name]

    def elements(self) -> tuple[Source | ServiceSystem, ...]:
        return (*self.sources, *self.systems)

    def _check_names(self) -> None:
        counts = Counter(element.name for element in self.elements())
        duplicates = sorted(name for name, count in counts.items() if count > 1)
        if duplicates:
            raise NetworkError(f"назви елементів повторюються: {duplicates}")
        if EXIT in counts:
            raise NetworkError(f"назва {EXIT!r} зарезервована для виходу з мережі")

    def _check_target(self, owner: str, route: Route) -> None:
        if route.target != EXIT and route.target not in self._by_name:
            raise NetworkError(
                f"{owner}: маршрут веде до невідомої СМО {route.target!r}"
            )

    def _check_condition(self, owner: str, route: Route) -> None:
        if route.blocked_if is None:
            return
        unknown = sorted(route.blocked_if.systems - self._by_name.keys())
        if unknown:
            raise NetworkError(f"{owner}: умова {route.blocked_if} згадує {unknown}")


def _is_count(value: float, minimum: int) -> bool:
    """Ціле число не менше за ``minimum`` або нескінченність."""
    return value >= minimum and (math.isinf(value) or float(value).is_integer())


def _check_routes(routes: Sequence[Route], owner: str) -> None:
    if not routes:
        raise NetworkError(f"{owner}: не задано жодного маршруту")
    probabilities = [r.probability for r in routes if r.probability is not None]
    priorities = [r.priority for r in routes if r.priority is not None]
    if probabilities and priorities:
        raise NetworkError(f"{owner}: не можна поєднувати ймовірності й пріоритети")
    all_weighted = len(probabilities) == len(routes)
    all_ranked = len(priorities) == len(routes)
    if len(routes) > 1 and not (all_weighted or all_ranked):
        raise NetworkError(
            f"{owner}: для розгалуження задайте ймовірність або пріоритет"
        )
    if len(set(priorities)) < len(priorities):
        raise NetworkError(f"{owner}: пріоритети маршрутів мають бути різними")
    if probabilities and not _is_distribution(probabilities):
        raise NetworkError(f"{owner}: ймовірності маршрутів мають бути > 0 і в сумі 1")


def _is_distribution(probabilities: Sequence[float]) -> bool:
    return min(probabilities) > 0 and math.isclose(sum(probabilities), 1)
