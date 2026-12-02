"""Текстовий звіт з довірчими інтервалами."""

from __future__ import annotations

import math
from collections.abc import Sequence

from qnet.network import Network
from qnet.replication import Metric, summarize, system_metric
from qnet.results import NetworkResult

SYSTEM_FIELDS = {
    "середня довжина черги": "mean_queue",
    "найбільша довжина черги": "max_queue",
    "середня кількість зайнятих пристроїв": "mean_busy",
    "середня кількість заблокованих пристроїв": "mean_blocked",
    "ймовірність відмови": "refusal_probability",
}


def report(
    network: Network, results: Sequence[NetworkResult], *, until: float, warmup: float
) -> str:
    unit = network.time_unit
    lines = [
        network.name,
        f"час {until:g} {unit}, перехідний період {warmup:g} {unit}, "
        f"прогонів {len(results)}",
        *_network_section(results, unit),
    ]
    for system in network.systems:
        lines += _system_section(results, system.name, unit)
    for source in network.sources:
        lines += _source_section(results, source.name)
    return "\n".join(lines)


def _network_section(results: Sequence[NetworkResult], unit: str) -> list[str]:
    return [
        _row(results, f"продуктивність, 1/{unit}", lambda r: r.throughput),
        _row(results, f"середній час у мережі, {unit}", lambda r: r.mean_time_inside),
        _row(results, "середня кількість запитів у мережі", lambda r: r.mean_inside),
        _row(results, "ймовірність відмови", lambda r: r.refusal_probability),
    ]


def _system_section(
    results: Sequence[NetworkResult], name: str, unit: str
) -> list[str]:
    fields = SYSTEM_FIELDS | {f"середній час очікування, {unit}": "mean_wait"}
    rows = [
        _row(results, label, system_metric(name, field))
        for label, field in fields.items()
    ]
    return [f"СМО {name}", *rows]


def _source_section(results: Sequence[NetworkResult], name: str) -> list[str]:
    return [
        f"Джерело {name}",
        _row(
            results, "частка часу блокування", lambda r: r.sources[name].blocked_share
        ),
    ]


def _row(results: Sequence[NetworkResult], label: str, metric: Metric) -> str:
    value = summarize(results, metric)
    interval = "" if math.isnan(value.half_width) else f" ± {value.half_width:.4g}"
    return f"  {label:<42}{value.mean:.4g}{interval}"
