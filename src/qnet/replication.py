"""Повторні незалежні прогони імітації та довірчі інтервали оцінок."""

from __future__ import annotations

import math
import os
import statistics
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial

from scipy import stats

from petri.seeds import spawn_seeds
from qnet.network import Network
from qnet.results import NetworkResult
from qnet.simulation import Simulation

CONFIDENCE = 0.95

Metric = Callable[[NetworkResult], float]


def system_metric(system: str, field: str) -> Metric:
    return lambda result: getattr(result.systems[system], field)


@dataclass(frozen=True)
class Estimate:
    mean: float
    std: float
    half_width: float

    @property
    def low(self) -> float:
        return self.mean - self.half_width

    @property
    def high(self) -> float:
        return self.mean + self.half_width

    def covers(self, value: float) -> bool:
        return self.low <= value <= self.high


def estimate(values: Sequence[float]) -> Estimate:
    """Середнє з довірчим інтервалом за розподілом Стьюдента."""
    runs = len(values)
    mean = statistics.fmean(values)
    if runs < 2 or not math.isfinite(mean):
        return Estimate(mean, math.nan, math.nan)
    std = statistics.stdev(values)
    quantile = float(stats.t.ppf((1 + CONFIDENCE) / 2, runs - 1))
    return Estimate(mean, std, quantile * std / math.sqrt(runs))


def replicate(
    network: Network,
    *,
    until: float,
    warmup: float = 0.0,
    runs: int,
    seed: int,
    workers: int | None = None,
) -> list[NetworkResult]:
    """Результати не залежать від кількості процесів ``workers``."""
    if runs < 1:
        raise ValueError("потрібен хоча б один прогін")
    job = partial(_single_run, network, until, warmup)
    seeds = spawn_seeds(seed, runs)
    if workers is None:
        workers = min(runs, os.cpu_count() or 1)
    if workers <= 1:
        return [job(s) for s in seeds]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(job, seeds))


def _single_run(
    network: Network, until: float, warmup: float, seed: int
) -> NetworkResult:
    return Simulation(network, seed=seed).run(until=until, warmup=warmup)


def summarize(results: Sequence[NetworkResult], metric: Metric) -> Estimate:
    return estimate([metric(result) for result in results])
