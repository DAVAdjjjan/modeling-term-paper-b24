"""Показники роботи ділянки та її витрати."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from qnet import NetworkResult, replicate, summarize
from study.common import RunConditions, estimate_record
from study.conveyor import ConveyorParameters, belt, build_conveyor


def simulate(
    params: ConveyorParameters, conditions: RunConditions, seed: int
) -> list[NetworkResult]:
    return replicate(
        build_conveyor(params),
        until=conditions.until,
        warmup=conditions.warmup,
        runs=conditions.runs,
        seed=seed,
    )


def time_on_site(result: NetworkResult) -> float:
    return result.mean_time_inside


def productivity(result: NetworkResult) -> float:
    return result.throughput


def parts_on_site(result: NetworkResult) -> float:
    return result.mean_inside


def returns_per_part(result: NetworkResult) -> float:
    generated = sum(source.generated for source in result.sources.values())
    returned = result.systems[belt(1)].arrivals
    return returned / generated if generated else math.nan


CONVEYOR_METRICS = {
    "productivity": productivity,
    "time_on_site": time_on_site,
    "returns_per_part": returns_per_part,
    "parts_on_site": parts_on_site,
}


def conveyor_summary(results: Sequence[NetworkResult]) -> dict[str, dict]:
    return {
        name: estimate_record(summarize(results, metric))
        for name, metric in CONVEYOR_METRICS.items()
    }


@dataclass(frozen=True)
class Costs:
    """Умовні вартості, у.о. за годину; ``part`` — за деталь на ділянці."""

    robot: float = 60.0
    place: float = 5.0
    part: float = 20.0

    def total(self, robots: int, places: int, parts: float) -> float:
        return self.robot * robots + self.place * robots * places + self.part * parts


COSTS = Costs()
