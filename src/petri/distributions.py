"""Закони розподілу часових затримок."""

from __future__ import annotations

import math
from dataclasses import dataclass
from random import Random
from typing import Protocol


class Delay(Protocol):
    @property
    def mean(self) -> float: ...

    def sample(self, rng: Random) -> float: ...


def _require_positive(**values: float) -> None:
    for name, value in values.items():
        if not 0 < value < math.inf:
            raise ValueError(f"параметр {name} має бути додатним, отримано {value}")


@dataclass(frozen=True)
class Exponential:
    mean: float

    def __post_init__(self) -> None:
        _require_positive(mean=self.mean)

    def sample(self, rng: Random) -> float:
        return rng.expovariate(1.0 / self.mean)

    def __str__(self) -> str:
        return f"exp({self.mean:g})"


@dataclass(frozen=True)
class Uniform:
    low: float
    high: float

    def __post_init__(self) -> None:
        if not 0 <= self.low < self.high < math.inf:
            raise ValueError(
                f"потрібно 0 ≤ min < max, отримано [{self.low}; {self.high}]"
            )

    @property
    def mean(self) -> float:
        return (self.low + self.high) / 2

    def sample(self, rng: Random) -> float:
        return rng.uniform(self.low, self.high)

    def __str__(self) -> str:
        return f"unif({self.low:g}; {self.high:g})"


@dataclass(frozen=True)
class Normal:
    """Від'ємні значення генеруються повторно, тож фактичне середнє дещо більше."""

    mean: float
    sd: float

    def __post_init__(self) -> None:
        _require_positive(mean=self.mean, sd=self.sd)

    def sample(self, rng: Random) -> float:
        while (value := rng.gauss(self.mean, self.sd)) < 0:
            pass
        return value

    def __str__(self) -> str:
        return f"norm({self.mean:g}; {self.sd:g})"


@dataclass(frozen=True)
class Erlang:
    mean: float
    k: int

    def __post_init__(self) -> None:
        _require_positive(mean=self.mean)
        if not isinstance(self.k, int) or self.k < 1:
            raise ValueError(f"порядок k має бути цілим ≥ 1, отримано {self.k}")

    def sample(self, rng: Random) -> float:
        return rng.gammavariate(self.k, self.mean / self.k)

    def __str__(self) -> str:
        return f"erlang({self.mean:g}; {self.k})"


@dataclass(frozen=True)
class Constant:
    value: float

    def __post_init__(self) -> None:
        if not 0 <= self.value < math.inf:
            raise ValueError(f"затримка має бути ≥ 0, отримано {self.value}")

    @property
    def mean(self) -> float:
        return self.value

    def sample(self, rng: Random) -> float:
        return self.value

    def __str__(self) -> str:
        return f"{self.value:g}"
