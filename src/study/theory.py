"""Аналітичні моделі для верифікації."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from itertools import pairwise, product
from typing import NamedTuple

import numpy as np


@dataclass(frozen=True)
class QueueMetrics:
    refusal_probability: float
    mean_queue: float
    mean_busy: float


def mmck(
    arrival_rate: float, service_rate: float, channels: int, places: int
) -> QueueMetrics:
    """СМО M/M/c/K, де K = channels + places."""
    load = arrival_rate / service_rate
    max_requests = channels + places
    weights = [1.0]
    for n in range(1, max_requests + 1):
        weights.append(weights[-1] * load / min(n, channels))
    total = sum(weights)
    p = [w / total for w in weights]
    return QueueMetrics(
        refusal_probability=p[-1],
        mean_queue=sum(max(0, n - channels) * p_n for n, p_n in enumerate(p)),
        mean_busy=sum(min(n, channels) * p_n for n, p_n in enumerate(p)),
    )


def erlang_b(channels: int, load: float) -> float:
    """Ймовірність відмови без черги за рекурентною формулою Ерланга."""
    b = 1.0
    for k in range(1, channels + 1):
        b = load * b / (k + load * b)
    return b


def ordered_overflow_utilizations(servers: int, load: float) -> list[float]:
    """Завантаження пристроїв без черги, які перевіряються в заданому порядку."""
    refused = [erlang_b(k, load) for k in range(servers + 1)]
    return [load * (before - after) for before, after in pairwise(refused)]


def jackson_rates(external: list[float], routing: list[list[float]]) -> list[float]:
    """Інтенсивності потоків λ = λ0 + Pᵀλ у мережі Джексона."""
    p = np.asarray(routing, dtype=float)
    lam0 = np.asarray(external, dtype=float)
    return np.linalg.solve(np.eye(len(lam0)) - p.T, lam0).tolist()


def mm1_mean_inside(arrival_rate: float, service_rate: float) -> float:
    rho = arrival_rate / service_rate
    if rho >= 1:
        return math.inf
    return rho / (1 - rho)


@dataclass(frozen=True)
class TandemMetrics:
    refusal_probability: float
    blocked_probability: float
    mean_inside_first: float
    mean_inside_second: float
    throughput: float


class State(NamedTuple):
    """Кількості запитів у першій і другій СМО та блокування першого пристрою."""

    first: int
    second: int
    blocked: bool


@dataclass(frozen=True)
class BlockingTandem:
    """Дві одноканальні СМО послідовно з блокуванням після обробки."""

    arrival_rate: float
    first_rate: float
    second_rate: float
    first_places: int
    second_places: int

    @property
    def first_limit(self) -> int:
        return 1 + self.first_places

    @property
    def second_limit(self) -> int:
        return 1 + self.second_places

    def states(self) -> list[State]:
        firsts, seconds = range(self.first_limit + 1), range(self.second_limit + 1)
        everything = (State(*s) for s in product(firsts, seconds, (False, True)))
        return [state for state in everything if self._possible(state)]

    def _possible(self, state: State) -> bool:
        second_full = state.second == self.second_limit
        return not state.blocked or (state.first >= 1 and second_full)

    def flows(self, state: State) -> Iterator[tuple[State, float]]:
        first, second, blocked = state
        if first < self.first_limit:
            yield State(first + 1, second, blocked), self.arrival_rate
        if first >= 1 and not blocked:
            if second < self.second_limit:
                yield State(first - 1, second + 1, False), self.first_rate
            else:
                yield State(first, second, True), self.first_rate
        if second >= 1:
            if blocked:
                yield State(first - 1, second, False), self.second_rate
            else:
                yield State(first, second - 1, False), self.second_rate

    def metrics(self) -> TandemMetrics:
        probabilities = stationary(self.states(), self.flows)

        def expect(function: Callable[[State], float]) -> float:
            return float(sum(p * function(s) for s, p in probabilities.items()))

        refusal = expect(lambda s: s.first == self.first_limit)
        return TandemMetrics(
            refusal_probability=refusal,
            blocked_probability=expect(lambda s: s.blocked),
            mean_inside_first=expect(lambda s: s.first),
            mean_inside_second=expect(lambda s: s.second),
            throughput=self.arrival_rate * (1 - refusal),
        )


def stationary(
    states: list[State], flows: Callable[[State], Iterable[tuple[State, float]]]
) -> dict[State, float]:
    """Розв'язок рівнянь рівноваги πQ = 0 з умовою нормування Σπ = 1."""
    index = {state: i for i, state in enumerate(states)}
    q = np.zeros((len(states), len(states)))
    for state in states:
        for target, rate in flows(state):
            q[index[state], index[target]] += rate
    np.fill_diagonal(q, -q.sum(axis=1))
    equations = np.vstack([q.T, np.ones(len(states))])
    rhs = np.zeros(len(states) + 1)
    rhs[-1] = 1.0
    pi = np.linalg.lstsq(equations, rhs, rcond=None)[0]
    return dict(zip(states, pi, strict=True))
