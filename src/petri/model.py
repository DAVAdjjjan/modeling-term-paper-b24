"""Петрі-об'єктна модель та алгоритм її імітації (алгоритм 3.4 посібника)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import partial
from random import Random

from petri.calendar import CALENDARS, Event, EventCalendar
from petri.net import Place, Transition
from petri.objects import PetriObject
from petri.seeds import spawn_seeds
from petri.trace import Phase, TraceEvent, TraceHook

Deposits = Mapping[Place, int]
"""Кількість маркерів, що надійшли до позицій у поточний момент."""

SettleHook = Callable[[Deposits], Iterable[Place]]
"""Викликається, коли переходів для запуску не лишилось. Повертає позиції, для яких
змінився стан запитів: залежні від них умови перевіряються ще раз. Так qnet
оголошує заблокованими запити, що не вийшли після обробки."""

StepHook = Callable[[float], None]
"""Викликається після кожного моменту часу."""

MAX_STARTS_PER_STEP = 1_000_000
"""Більше запусків за один момент означає нескінченний миттєвий цикл."""


class CandidateSet:
    """Петрі-об'єкти, у яких міг з'явитися перехід з виконаною умовою запуску."""

    def __init__(self, rng: Random) -> None:
        self._rng = rng
        self._objects: list[PetriObject] = []
        self._members: set[PetriObject] = set()

    def add(self, obj: PetriObject) -> None:
        if obj not in self._members:
            self._members.add(obj)
            self._objects.append(obj)

    def add_all(self, objects: Iterable[PetriObject]) -> None:
        for obj in objects:
            self.add(obj)

    def pop_random(self) -> PetriObject:
        """Порядок перегляду Петрі-об'єктів випадковий, як у посібнику."""
        k = int(self._rng.random() * len(self._objects))
        obj = self._objects[k]
        # Порядок у списку неважливий: на місце вилученого об'єкта стає останній.
        self._objects[k] = self._objects[-1]
        self._objects.pop()
        self._members.remove(obj)
        return obj

    def __len__(self) -> int:
        return len(self._objects)


class PetriObjectModel:
    def __init__(
        self,
        objects: Sequence[PetriObject],
        *,
        seed: int | None = None,
        calendar: str = "heap",
        trace: TraceHook | None = None,
        settle: SettleHook | None = None,
        on_step: StepHook | None = None,
    ) -> None:
        self.objects = tuple(objects)
        self._calendar: EventCalendar = CALENDARS[calendar]()
        self._trace = trace
        self._settle = settle
        self._on_step = on_step
        self._time = 0.0
        self._window_start = 0.0
        self._events_processed = 0
        self._starts_in_step = 0
        self._started = False
        self._deposits: dict[Place, int] = {}

        *object_seeds, order_seed = spawn_seeds(seed, len(self.objects) + 1)
        for obj, obj_seed in zip(self.objects, object_seeds, strict=True):
            obj.rng = Random(obj_seed)
        self._candidates = CandidateSet(Random(order_seed))
        self._candidates.add_all(self.objects)
        self._watchers = self._objects_by_watched_place()
        self._schedule_guard_checks()

    @property
    def time(self) -> float:
        return self._time

    @property
    def window_start(self) -> float:
        return self._window_start

    @property
    def events_processed(self) -> int:
        return self._events_processed

    @property
    def pending_events(self) -> int:
        return len(self._calendar)

    def deposited_now(self, place: Place) -> int:
        """Кількість маркерів, що надійшли до позиції в поточний момент."""
        return self._deposits.get(place, 0)

    def places(self) -> Iterable[Place]:
        return dict.fromkeys(place for obj in self.objects for place in obj.places)

    def transitions(self) -> Iterable[Transition]:
        return (t for obj in self.objects for t in obj.transitions)

    def advance(self, until: float) -> None:
        """Виконує всі події з моментами не пізніше ``until``."""
        if until < self._time:
            raise ValueError(f"момент {until} уже минув")
        if not self._started:
            # Запуски можливі вже за початкового маркірування.
            self._started = True
            self._step()
        while event := self._calendar.pop_due(until):
            self._process_moment(event)
        self._time = until

    def reset_statistics(self) -> None:
        """Починає спостереження з поточного моменту; стан моделі зберігається."""
        self._window_start = self._time
        for place in self.places():
            place.reset_statistics(self._time)
        for transition in self.transitions():
            transition.reset_statistics(self._time)

    def _process_moment(self, first: Event) -> None:
        """Усі події одного моменту, а потім — запуски."""
        self._time = first.time
        self._execute(first)
        while event := self._calendar.pop_due(self._time):
            self._execute(event)
        self._step()

    def _execute(self, event: Event) -> None:
        self._events_processed += 1
        event.action()

    def _step(self) -> None:
        """Запускає переходи, доки є що запускати."""
        self._starts_in_step = 0
        while True:
            self._start_candidates()
            self._settle_places()
            if not self._candidates:
                break
        if self._on_step is not None:
            self._on_step(self._time)
        self._deposits.clear()

    def _start_candidates(self) -> None:
        while self._candidates:
            obj = self._candidates.pop_random()
            while transition := obj.choose(self._time):
                self._start(obj, transition)

    def _settle_places(self) -> None:
        if self._settle is not None:
            for place in self._settle(self._deposits):
                self._notify(place)

    def _start(self, obj: PetriObject, transition: Transition) -> None:
        self._count_start()
        for arc in transition.inputs:
            arc.place.take(self._time, arc.weight)
            self._notify(arc.place)
        exit_time = transition.start(self._time, obj.rng)
        self._record(Phase.START, obj, transition)
        if exit_time > self._time:
            self._calendar.schedule(exit_time, partial(self._finish, obj, transition))
        else:
            self._finish(obj, transition)

    def _finish(self, obj: PetriObject, transition: Transition) -> None:
        transition.finish(self._time)
        for arc in transition.outputs:
            arc.place.put(self._time, arc.weight)
            self._deposits[arc.place] = self._deposits.get(arc.place, 0) + arc.weight
            self._notify(arc.place)
        self._record(Phase.FINISH, obj, transition)

    def _count_start(self) -> None:
        self._starts_in_step += 1
        if self._starts_in_step > MAX_STARTS_PER_STEP:
            raise RuntimeError(f"миттєвий цикл у момент {self._time}")

    def _notify(self, place: Place) -> None:
        self._candidates.add_all(self._watchers.get(place, ()))

    def _record(self, phase: Phase, obj: PetriObject, transition: Transition) -> None:
        if self._trace is not None:
            self._trace(TraceEvent(self._time, phase, obj.name, transition.name))

    def _objects_by_watched_place(self) -> dict[Place, list[PetriObject]]:
        watchers: dict[Place, list[PetriObject]] = defaultdict(list)
        for obj in self.objects:
            for place in obj.watched_places():
                watchers[place].append(obj)
        return watchers

    def _schedule_guard_checks(self) -> None:
        objects_by_moment: dict[float, list[PetriObject]] = defaultdict(list)
        for obj in self.objects:
            for moment in obj.check_moments():
                objects_by_moment[moment].append(obj)
        for moment in sorted(objects_by_moment):
            # У момент 0 і так переглядаються всі об'єкти.
            if moment > 0:
                check = partial(self._candidates.add_all, objects_by_moment[moment])
                self._calendar.schedule(moment, check)
