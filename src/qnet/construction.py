"""Конструювання Петрі-об'єктної моделі за описом мережі масового обслуговування."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from petri import Guard, PetriObject, Place, Transition
from qnet.conditions import Condition, NetworkState
from qnet.elements import (
    Branch,
    SourceNet,
    SystemNet,
    build_branching,
    build_source,
    build_system,
)
from qnet.network import EXIT, Network, ServiceSystem, Source


@dataclass(frozen=True)
class RouteGuard:
    """Маршрут відкритий, якщо B(S, t) = 0."""

    blocked_if: Condition
    state: NetworkState
    places: tuple[Place, ...]

    @property
    def time_points(self) -> tuple[float, ...]:
        return self.blocked_if.time_points

    def allows(self, time: float) -> bool:
        return not self.blocked_if.holds(self.state, time)


@dataclass(frozen=True)
class NetworkParts:
    """Петрі-об'єкти мережі та позиції й переходи, потрібні для статистики."""

    objects: tuple[PetriObject, ...]
    sources: dict[str, SourceNet]
    systems: dict[str, SystemNet]
    routing: dict[str, tuple[Transition, ...]]
    exit: Place

    def element(self, name: str) -> SourceNet | SystemNet:
        return self.sources.get(name) or self.systems[name]


def construct(network: Network, state: NetworkState) -> NetworkParts:
    """Умови блокування запам'ятовують ``state`` і читають його під час імітації."""
    sources = {s.name: build_source(s) for s in network.sources}
    systems = {s.name: build_system(s) for s in network.systems}
    exit_place = Place("Вихід")
    entries = {EXIT: exit_place} | {name: s.entry for name, s in systems.items()}

    nets: dict[str, SourceNet | SystemNet] = {**sources, **systems}
    branchings: dict[str, PetriObject] = {}
    for element in network.elements():
        net = nets[element.name]
        branches = _branches(element, entries, systems, state)
        branchings[element.name] = build_branching(
            element.name, net.output, branches, net.release
        )
    return NetworkParts(
        objects=(
            *(net.petri_object for net in nets.values()),
            *branchings.values(),
            PetriObject("Вихід", [exit_place], []),
        ),
        sources=sources,
        systems=systems,
        routing={name: b.transitions for name, b in branchings.items()},
        exit=exit_place,
    )


def _branches(
    element: Source | ServiceSystem,
    entries: Mapping[str, Place],
    systems: Mapping[str, SystemNet],
    state: NetworkState,
) -> list[Branch]:
    return [
        Branch(route, entries[route.target], _guard(route.blocked_if, systems, state))
        for route in element.routes
    ]


def _guard(
    blocked_if: Condition | None,
    systems: Mapping[str, SystemNet],
    state: NetworkState,
) -> Guard | None:
    if blocked_if is None:
        return None
    places = [
        place
        for name in sorted(blocked_if.systems)
        for place in systems[name].petri_object.places
    ]
    return RouteGuard(blocked_if, state, tuple(places))
