"""Статистика величин, що змінюються в моменти подій."""

from __future__ import annotations


class TimeWeighted:
    """Зважене за часом середнє невід'ємної величини (формула 3.2 посібника).

    Значення нульової тривалості не впливають ні на середнє, ні на максимум.
    """

    __slots__ = ("area", "last_change", "maximum", "start", "value")

    def __init__(self, value: float = 0.0) -> None:
        self.value = value
        self.start = 0.0
        self.last_change = 0.0
        self.area = 0.0
        self.maximum = 0.0

    def update(self, time: float, value: float) -> None:
        if time > self.last_change:
            self.area += self.value * (time - self.last_change)
            self.last_change = time
            if self.value > self.maximum:
                self.maximum = self.value
        self.value = value

    def add(self, time: float, delta: float) -> None:
        self.update(time, self.value + delta)

    def reset(self, time: float) -> None:
        self.start = self.last_change = time
        self.area = 0.0
        self.maximum = 0.0

    def mean(self, time: float) -> float:
        duration = time - self.start
        if duration <= 0:
            return self.value
        return (self.area + self.value * (time - self.last_change)) / duration

    def peak(self, time: float) -> float:
        if time > self.last_change:
            return max(self.maximum, self.value)
        return self.maximum
