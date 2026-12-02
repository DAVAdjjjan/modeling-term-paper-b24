"""Петрі-об'єкти, еквівалентні елементам мережі масового обслуговування.

Маркери до позицій «Генератор», «Пристрої» та «Місця» повертає розгалуження, коли
запит виходить з елемента. Тому заблокований запит зупиняє джерело або утримує
пристрій і місце СМО.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from petri import Arc, Guard, PetriObject, Place, Transition
from petri.distributions import Constant
from qnet.network import Route, ServiceSystem, Source

ARRIVAL, SERVICE = "Надходження", "Обробка"
ADMISSION, REFUSAL = "Прийом", "Відмова"
ROUTE_PREFIX, BRANCHING_PREFIX = "→ ", "Розгалуження "

IMMEDIATE = Constant(0.0)


@dataclass(frozen=True)
class SourceNet:
    petri_object: PetriObject
    generator: Place
    output: Place
    timed_transition: Transition

    @property
    def release(self) -> tuple[Place, ...]:
        """Позиції, до яких повертаються маркери після виходу запиту."""
        return (self.generator,)


@dataclass(frozen=True)
class LimitedQueue:
    """Обмежена черга: запит, якому немає місця, потрапляє до позиції «Відмови».

    ``free_slots`` — вільні місця в черзі й на пристроях разом, на початку max + c.
    """

    free_slots: Place
    waiting: Place
    refused: Place
    admission: Transition
    refusal: Transition

    @property
    def places(self) -> tuple[Place, ...]:
        return self.free_slots, self.waiting, self.refused

    @property
    def transitions(self) -> tuple[Transition, ...]:
        return self.admission, self.refusal


@dataclass(frozen=True)
class SystemNet:
    """``devices`` немає, якщо кількість пристроїв необмежена, ``limit`` — якщо
    необмежена черга; тоді чергою є позиція ``entry``."""

    petri_object: PetriObject
    entry: Place
    devices: Place | None
    limit: LimitedQueue | None
    output: Place
    timed_transition: Transition

    @property
    def queue(self) -> Place:
        return self.limit.waiting if self.limit else self.entry

    @property
    def release(self) -> tuple[Place, ...]:
        """Позиції, до яких повертаються маркери після виходу запиту."""
        free_slots = self.limit.free_slots if self.limit else None
        return tuple(p for p in (self.devices, free_slots) if p is not None)


@dataclass(frozen=True)
class Branch:
    route: Route
    target: Place
    guard: Guard | None


def build_source(source: Source) -> SourceNet:
    generator = Place(f"{source.name}.Генератор", tokens=1)
    output = Place(f"{source.name}.Згенеровано")
    arrival = Transition(
        ARRIVAL,
        source.interval,
        inputs=[Arc(generator)],
        outputs=[Arc(output)],
        first_delay=source.first_arrival,
    )
    petri_object = PetriObject(source.name, [generator, output], [arrival])
    return SourceNet(petri_object, generator, output, arrival)


def build_system(system: ServiceSystem) -> SystemNet:
    entry = Place(f"{system.name}.Вхід")
    output = Place(f"{system.name}.Оброблено")
    devices = _devices(system)
    limit = _limited_queue(system, entry)

    places: list[Place] = [entry]
    transitions: list[Transition] = []
    queue = entry
    if limit is not None:
        places += limit.places
        transitions += limit.transitions
        queue = limit.waiting
    service_inputs = [Arc(queue)]
    if devices is not None:
        places.append(devices)
        service_inputs.append(Arc(devices))

    service = Transition(
        SERVICE, system.service, inputs=service_inputs, outputs=[Arc(output)]
    )
    petri_object = PetriObject(system.name, [*places, output], [*transitions, service])
    return SystemNet(petri_object, entry, devices, limit, output, service)


def _devices(system: ServiceSystem) -> Place | None:
    if math.isinf(system.channels):
        return None
    return Place(f"{system.name}.Пристрої", tokens=int(system.channels))


def _limited_queue(system: ServiceSystem, entry: Place) -> LimitedQueue | None:
    if math.isinf(system.capacity):
        return None
    total_slots = int(system.capacity + system.channels)
    free_slots = Place(f"{system.name}.Місця", tokens=total_slots)
    waiting = Place(f"{system.name}.Черга")
    refused = Place(f"{system.name}.Відмови")
    admission = Transition(
        ADMISSION,
        IMMEDIATE,
        inputs=[Arc(entry), Arc(free_slots)],
        outputs=[Arc(waiting)],
        priority=1,
    )
    refusal = Transition(
        REFUSAL, IMMEDIATE, inputs=[Arc(entry)], outputs=[Arc(refused)]
    )
    return LimitedQueue(free_slots, waiting, refused, admission, refusal)


def build_branching(
    owner: str, origin: Place, branches: Sequence[Branch], release: Sequence[Place]
) -> PetriObject:
    """``origin`` — позиція запитів, що виходять з елемента ``owner``."""
    transitions = [_route_transition(branch, origin, release) for branch in branches]
    places = dict.fromkeys((origin, *(b.target for b in branches), *release))
    return PetriObject(f"{BRANCHING_PREFIX}{owner}", places, transitions)


def _route_transition(
    branch: Branch, origin: Place, release: Sequence[Place]
) -> Transition:
    route = branch.route
    return Transition(
        f"{ROUTE_PREFIX}{route.target}",
        IMMEDIATE,
        inputs=[Arc(origin)],
        outputs=[Arc(p) for p in (branch.target, *release)],
        priority=route.priority or 0,
        probability=route.probability or 1.0,
        guard=branch.guard,
    )
