"""Петрі-об'єкт (таблиця 3.3 посібника)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from random import Random

from petri.net import Guard, Place, Transition


class PetriObject:
    """Іменована мережа Петрі.

    Об'єкти з'єднуються ототожненням позицій: спільна позиція — це той самий
    ``Place`` у кількох Петрі-об'єктах.
    """

    def __init__(
        self, name: str, places: Iterable[Place], transitions: Iterable[Transition]
    ) -> None:
        self.name = name
        self.places = tuple(places)
        self.transitions = tuple(transitions)
        self.rng = Random()

    def choose(self, time: float) -> Transition | None:
        """Найвищий пріоритет, серед рівних — випадковий вибір за b."""
        enabled = [t for t in self.transitions if t.enabled(time)]
        if not enabled:
            return None
        top = max(t.priority for t in enabled)
        candidates = [t for t in enabled if t.priority == top]
        if len(candidates) == 1:
            return candidates[0]
        weights = [t.probability for t in candidates]
        return self.rng.choices(candidates, weights=weights)[0]

    def watched_places(self) -> Iterable[Place]:
        """Позиції, від яких залежить запуск переходів об'єкта."""
        inputs = [arc.place for t in self.transitions for arc in t.inputs]
        guarded = [place for guard in self._guards() for place in guard.places]
        return dict.fromkeys([*inputs, *guarded])

    def check_moments(self) -> Iterator[float]:
        """Моменти, у які запуск може стати можливим без зміни маркірування.

        Нестроге порівняння часу з числом змінюється одразу після цього числа,
        тому перевірка потрібна і в сам момент, і в найближчий наступний.
        """
        for guard in self._guards():
            for point in guard.time_points:
                yield point
                yield math.nextafter(point, math.inf)

    def _guards(self) -> Iterator[Guard]:
        return (t.guard for t in self.transitions if t.guard is not None)

    def __repr__(self) -> str:
        return f"PetriObject({self.name!r})"
