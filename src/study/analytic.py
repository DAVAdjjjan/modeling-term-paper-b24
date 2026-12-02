"""Порівняння імітації з аналітичними моделями."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from qnet import (
    Metric,
    Network,
    NetworkResult,
    ServiceSystem,
    Source,
    load_network,
    replicate,
    summarize,
    system_metric,
)
from study import theory
from study.common import MODELS, Seeds, estimate_record

ANALYTIC_TIME = 20_000.0
ANALYTIC_WARMUP = 1_000.0
ANALYTIC_RUNS = 20
RECHECK_TIME = 80_000.0
RECHECK_RUNS = 100


@dataclass(frozen=True)
class Check:
    quantity: str
    theory: float
    metric: Metric


def mmck_checks(network: Network) -> list[Check]:
    d = network.system("D")
    m = theory.mmck(
        arrival_rate=1 / network.sources[0].interval.mean,
        service_rate=1 / d.service.mean,
        channels=int(d.channels),
        places=int(d.capacity),
    )
    refusal = system_metric("D", "refusal_probability")
    queue, busy = system_metric("D", "mean_queue"), system_metric("D", "mean_busy")
    return [
        Check("ймовірність відмови", m.refusal_probability, refusal),
        Check("середня довжина черги", m.mean_queue, queue),
        Check("середня кількість зайнятих пристроїв", m.mean_busy, busy),
    ]


def overflow_checks(network: Network) -> list[Check]:
    routes = sorted(network.sources[0].routes, key=lambda r: r.priority, reverse=True)
    servers = [route.target for route in routes]
    load = network.system(servers[0]).service.mean / network.sources[0].interval.mean
    refusal = theory.erlang_b(len(servers), load)
    utilizations = theory.ordered_overflow_utilizations(len(servers), load)
    checks = [Check("ймовірність відмови", refusal, lambda r: r.refusal_probability)]
    for name, value in zip(servers, utilizations, strict=True):
        metric = system_metric(name, "utilization")
        checks.append(Check(f"завантаження пристрою {name}", value, metric))
    return checks


def blocking_checks(network: Network) -> list[Check]:
    d1, d2 = network.system("D1"), network.system("D2")
    m = theory.BlockingTandem(
        arrival_rate=1 / network.sources[0].interval.mean,
        first_rate=1 / d1.service.mean,
        second_rate=1 / d2.service.mean,
        first_places=int(d1.capacity),
        second_places=int(d2.capacity),
    ).metrics()
    refusal = system_metric("D1", "refusal_probability")
    blocked = system_metric("D1", "blocked_share")
    inside = {name: system_metric(name, "mean_inside") for name in ("D1", "D2")}
    return [
        Check("ймовірність відмови на вході D1", m.refusal_probability, refusal),
        Check("частка часу блокування D1", m.blocked_probability, blocked),
        Check("середня кількість запитів у D1", m.mean_inside_first, inside["D1"]),
        Check("середня кількість запитів у D2", m.mean_inside_second, inside["D2"]),
        Check("продуктивність", m.throughput, lambda r: r.throughput),
    ]


def jackson_checks(network: Network) -> list[Check]:
    names = [system.name for system in network.systems]
    routing = [[_probability(network.system(a), b) for b in names] for a in names]
    arrival_rate = 1 / network.sources[0].interval.mean
    external = [arrival_rate * _probability(network.sources[0], name) for name in names]
    rates = theory.jackson_rates(external, routing)
    return [
        Check(
            f"середня кількість запитів у {name}",
            theory.mm1_mean_inside(rate, 1 / network.system(name).service.mean),
            system_metric(name, "mean_inside"),
        )
        for name, rate in zip(names, rates, strict=True)
    ]


def _probability(element: Source | ServiceSystem, target: str) -> float:
    return sum(r.probability or 1.0 for r in element.routes if r.target == target)


ANALYTIC_MODELS: dict[str, Callable[[Network], list[Check]]] = {
    "verify_mmck": mmck_checks,
    "verify_overflow": overflow_checks,
    "verify_blocking": blocking_checks,
    "verify_jackson": jackson_checks,
}


def run_analytic_checks() -> list[dict]:
    rows = []
    for model, build_checks in ANALYTIC_MODELS.items():
        network = load_network(MODELS / f"{model}.toml")
        rows += compare_with_theory(network, build_checks(network))
    return rows


def compare_with_theory(network: Network, checks: list[Check]) -> list[dict]:
    """Величини поза довірчим інтервалом перевіряються ще раз на більшій вибірці."""
    results = replicate(
        network,
        until=ANALYTIC_TIME,
        warmup=ANALYTIC_WARMUP,
        runs=ANALYTIC_RUNS,
        seed=Seeds.VERIFICATION,
    )
    rows = [{"network": network.name} | _compare(c, results) for c in checks]
    outside = [
        (check, row)
        for check, row in zip(checks, rows, strict=True)
        if not row["inside_interval"]
    ]
    if outside:
        larger = _larger_sample(network)
        for check, row in outside:
            row["recheck"] = _compare(check, larger)
    return rows


def _larger_sample(network: Network) -> list[NetworkResult]:
    return replicate(
        network,
        until=RECHECK_TIME,
        warmup=ANALYTIC_WARMUP,
        runs=RECHECK_RUNS,
        seed=Seeds.RECHECK,
    )


def _compare(check: Check, results: list[NetworkResult]) -> dict:
    value = summarize(results, check.metric)
    return {
        "quantity": check.quantity,
        "theory": check.theory,
        "simulation": estimate_record(value),
        "inside_interval": value.covers(check.theory),
        "relative_error": abs(value.mean - check.theory) / check.theory,
    }
