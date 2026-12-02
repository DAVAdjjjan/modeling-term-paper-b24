"""Імітація мережі масового обслуговування на основі Петрі-об'єктної моделі."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable
from typing import NamedTuple

from petri import Deposits, PetriObjectModel, Place, TraceHook
from qnet.construction import construct
from qnet.network import Network, ServiceSystem
from qnet.results import NetworkResult, SourceResult, SystemResult

StepObserver = Callable[["Simulation", float], None]


class SystemState(NamedTuple):
    queue: int
    busy: int
    free: float


class Simulation:
    """Імітація мережі; водночас це стан мережі для умов блокування.

    Стан читається з маркірування позицій. Запит у позиції «Оброблено» може бути
    щойно обробленим (його маршрути в цей момент ще перевіряються, пристрій вважається
    зайнятим) або заблокованим (жоден маршрут для нього не відкрився).
    """

    def __init__(
        self,
        network: Network,
        *,
        seed: int | None = None,
        calendar: str = "heap",
        trace: TraceHook | None = None,
        observer: StepObserver | None = None,
    ) -> None:
        self.network = network
        self._observer = observer
        self._parts = construct(network, state=self)
        self._blocked_attempts: Counter[str] = Counter()
        # Запити цього моменту, які вже вийшли або оголошені заблокованими.
        self._checked: dict[Place, int] = {}
        self._element_by_output = {
            self._parts.element(e.name).output: e.name for e in network.elements()
        }
        self._model = PetriObjectModel(
            self._parts.objects,
            seed=seed,
            calendar=calendar,
            trace=trace,
            settle=self._settle,
            on_step=self._after_step,
        )

    def run(self, until: float, warmup: float = 0.0) -> NetworkResult:
        if not 0 <= warmup < until:
            raise ValueError("потрібно 0 ≤ warmup < until")
        if warmup > 0:
            self.advance(warmup)
            self.reset_statistics()
        self.advance(until)
        return self.result()

    def advance(self, until: float) -> None:
        self._model.advance(until)

    def reset_statistics(self) -> None:
        self._model.reset_statistics()
        self._blocked_attempts.clear()

    def marking(self) -> dict[str, int]:
        return {place.name: place.tokens for place in self._model.places()}

    @property
    def time(self) -> float:
        return self._model.time

    @property
    def events_processed(self) -> int:
        return self._model.events_processed

    @property
    def pending_events(self) -> int:
        return self._model.pending_events

    @property
    def requests_inside(self) -> int:
        return sum(self.inside(system.name) for system in self.network.systems)

    def next_exit(self, element: str) -> float:
        """Момент найближчого виходу з елемента; ∞, якщо елемент не працює."""
        return self._parts.element(element).timed_transition.next_exit()

    def queue(self, system: str) -> int:
        return self._state(system).queue

    def capacity(self, system: str) -> float:
        return self.network.system(system).capacity

    def busy(self, system: str) -> int:
        return self._state(system).busy

    def blocked(self, system: str) -> int:
        output = self._parts.systems[system].output
        return output.tokens - self._just_processed(output)

    def free(self, system: str) -> float:
        return self._state(system).free

    def inside(self, system: str) -> int:
        state = self._state(system)
        return state.queue + state.busy + self.blocked(system)

    def result(self) -> NetworkResult:
        systems = {s.name: self._system_result(s) for s in self.network.systems}
        sources = {s.name: self._source_result(s.name) for s in self.network.sources}
        return NetworkResult(
            duration=self._duration,
            systems=systems,
            sources=sources,
            exited=self._parts.exit.deposited,
            refused=sum(s.refusals for s in systems.values()),
            mean_inside=sum(s.mean_inside for s in systems.values()),
        )

    @property
    def _duration(self) -> float:
        return self.time - self._model.window_start

    def _source_result(self, name: str) -> SourceResult:
        output = self._parts.sources[name].output
        return SourceResult(
            generated=self._routed(name),
            blocked_attempts=self._blocked_attempts[name],
            # У вихідній позиції затримуються лише заблоковані запити.
            blocked_share=output.marking.mean(self.time),
        )

    def _system_result(self, system: ServiceSystem) -> SystemResult:
        net = self._parts.systems[system.name]
        arrivals = net.entry.deposited
        refusals = net.limit.refusal.started if net.limit else 0
        accepted = arrivals - refusals
        mean_queue = net.queue.marking.mean(self.time)
        total_wait = mean_queue * self._duration
        return SystemResult(
            channels=system.channels,
            arrivals=arrivals,
            refusals=refusals,
            processed=self._routed(system.name),
            blocked_attempts=self._blocked_attempts[system.name],
            mean_queue=mean_queue,
            max_queue=net.queue.marking.peak(self.time),
            mean_busy=net.timed_transition.busy_channels.mean(self.time),
            mean_blocked=net.output.marking.mean(self.time),
            mean_wait=total_wait / accepted if accepted else 0.0,
        )

    def _routed(self, name: str) -> int:
        """Кількість запитів, що вийшли з елемента; заблоковані ще не вийшли."""
        return sum(t.started for t in self._parts.routing[name])

    def _state(self, system: str) -> SystemState:
        """Стан так, ніби СМО вже прийняла запити, що чекають у позиції «Вхід».

        Інакше умова блокування не бачила б щойно переданого запиту, і на одне
        вільне місце можна було б передати кілька запитів.
        """
        net = self._parts.systems[system]
        waiting = net.queue.tokens
        if net.limit:
            waiting += min(net.entry.tokens, net.limit.free_slots.tokens)
        busy = int(net.timed_transition.busy_channels.value)
        busy += self._just_processed(net.output)
        if net.devices is None:
            return SystemState(queue=0, busy=busy + waiting, free=math.inf)
        starting = min(net.devices.tokens, waiting)
        return SystemState(
            queue=waiting - starting,
            busy=busy + starting,
            free=net.devices.tokens - starting,
        )

    def _just_processed(self, output: Place) -> int:
        """Запити цього моменту, маршрути яких ще перевіряються.

        Частина з них могла вже вийти, тому не більше за маркери.
        """
        deposited = self._model.deposited_now(output)
        unchecked = deposited - self._checked.get(output, 0)
        return min(unchecked, output.tokens)

    def _settle(self, deposits: Deposits) -> list[Place]:
        """Запити, що не вийшли одразу, стають заблокованими."""
        newly_blocked = []
        for place in deposits:
            name = self._element_by_output.get(place)
            count = self._just_processed(place) if name else 0
            if count > 0:
                self._blocked_attempts[name] += count
                self._checked[place] = deposits[place]
                newly_blocked.append(place)
        return newly_blocked

    def _after_step(self, time: float) -> None:
        if self._observer is not None:
            self._observer(self, time)
        # Лише тепер: спостерігач має бачити заблоковані запити заблокованими.
        self._checked.clear()
