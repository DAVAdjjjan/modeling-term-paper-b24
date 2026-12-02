"""Календар подій у двох реалізаціях: двійкова купа й перегляд усіх подій."""

from __future__ import annotations

import heapq
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import count
from typing import Protocol


@dataclass(order=True, frozen=True)
class Event:
    """Події одного моменту виконуються в порядку планування."""

    time: float
    sequence: int
    action: Callable[[], None] = field(compare=False)


class EventCalendar(Protocol):
    def schedule(self, time: float, action: Callable[[], None]) -> None: ...

    def pop_due(self, until: float) -> Event | None:
        """Вилучає найближчу подію, якщо її момент не пізніше ``until``."""
        ...

    def __len__(self) -> int: ...


class HeapCalendar:
    def __init__(self) -> None:
        self._events: list[Event] = []
        self._sequence = count()

    def schedule(self, time: float, action: Callable[[], None]) -> None:
        heapq.heappush(self._events, Event(time, next(self._sequence), action))

    def pop_due(self, until: float) -> Event | None:
        if self._events and self._events[0].time <= until:
            return heapq.heappop(self._events)
        return None

    def __len__(self) -> int:
        return len(self._events)


class ScanCalendar:
    def __init__(self) -> None:
        self._events: list[Event] = []
        self._sequence = count()

    def schedule(self, time: float, action: Callable[[], None]) -> None:
        self._events.append(Event(time, next(self._sequence), action))

    def pop_due(self, until: float) -> Event | None:
        if not self._events:
            return None
        nearest = min(range(len(self._events)), key=self._events.__getitem__)
        if self._events[nearest].time > until:
            return None
        # Порядок у списку неважливий: на місце вилученої події стає остання.
        event = self._events[nearest]
        self._events[nearest] = self._events[-1]
        self._events.pop()
        return event

    def __len__(self) -> int:
        return len(self._events)


CALENDARS: dict[str, Callable[[], EventCalendar]] = {
    "heap": HeapCalendar,
    "scan": ScanCalendar,
}
