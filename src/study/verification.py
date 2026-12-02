"""Верифікація: протоколи подій, аналітичні моделі, варіювання вхідних змінних."""

from __future__ import annotations

from dataclasses import asdict

from qnet import Simulation, summarize, system_metric
from study.analytic import (
    ANALYTIC_RUNS,
    ANALYTIC_TIME,
    ANALYTIC_WARMUP,
    RECHECK_RUNS,
    RECHECK_TIME,
    run_analytic_checks,
)
from study.common import RunConditions, Seeds, save
from study.conveyor import ConveyorParameters, Policy, belt, build_conveyor, robot
from study.metrics import conveyor_summary, simulate
from study.protocol import blocking_protocol, time_condition_protocol

CONVEYOR_CONDITIONS = RunConditions(until=10_000.0, warmup=500.0, runs=10)
CALENDAR_TIME = 2_000.0

CONVEYOR_VARIANTS: list[tuple[str, ConveyorParameters]] = [
    ("базовий варіант (посібник)", ConveyorParameters()),
    ("менша інтенсивність надходження", ConveyorParameters(arrival_mean=1 / 3)),
    ("більша інтенсивність надходження", ConveyorParameters(arrival_mean=1 / 4.5)),
    ("без місць очікування", ConveyorParameters(places=0)),
    ("два місця очікування", ConveyorParameters(places=2)),
    ("повільніша стрічка", ConveyorParameters(travel=1.0)),
    ("шість роботів", ConveyorParameters(robots=6)),
    ("швидша обробка", ConveyorParameters(service_mean=0.8)),
    (
        "очікування біля останнього робота",
        ConveyorParameters(policy=Policy.WAIT_AT_LAST),
    ),
    (
        "очікування біля першого робота",
        ConveyorParameters(policy=Policy.WAIT_AT_FIRST),
    ),
]


def conveyor_row(label: str, params: ConveyorParameters) -> dict:
    results = simulate(params, CONVEYOR_CONDITIONS, Seeds.VERIFICATION)
    numbers = range(1, params.robots + 1)
    blocked = summarize(
        results, lambda r: sum(r.systems[belt(i)].mean_blocked for i in numbers)
    )
    utilization = {
        robot(i): summarize(results, system_metric(robot(i), "utilization")).mean
        for i in numbers
    }
    return conveyor_summary(results) | {
        "label": label,
        "parameters": asdict(params),
        "utilization": utilization,
        "blocked_on_belt": blocked.mean,
    }


def calendar_identity() -> dict:
    """Обидва календарі мають дати однакові результати."""
    network = build_conveyor(ConveyorParameters(policy=Policy.WAIT_AT_LAST))
    heap = Simulation(network, seed=Seeds.VERIFICATION, calendar="heap")
    scan = Simulation(network, seed=Seeds.VERIFICATION, calendar="scan")
    return {
        "until": CALENDAR_TIME,
        "identical": heap.run(CALENDAR_TIME) == scan.run(CALENDAR_TIME),
        "events": heap.events_processed,
    }


def main() -> None:
    analytic_rows = run_analytic_checks()
    path = save(
        "verification",
        {
            "analytic": {
                "until": ANALYTIC_TIME,
                "warmup": ANALYTIC_WARMUP,
                "runs": ANALYTIC_RUNS,
                "rows": analytic_rows,
            },
            "recheck": {"until": RECHECK_TIME, "runs": RECHECK_RUNS},
            "trace": blocking_protocol(),
            "trace_time": time_condition_protocol(),
            "conveyor": {
                "until": CONVEYOR_CONDITIONS.until,
                "warmup": CONVEYOR_CONDITIONS.warmup,
                "runs": CONVEYOR_CONDITIONS.runs,
                "rows": [conveyor_row(*variant) for variant in CONVEYOR_VARIANTS],
            },
            "calendars": calendar_identity(),
        },
    )
    for row in analytic_rows:
        mark = "так" if row["inside_interval"] else "ні"
        print(f"{row['network']}: {row['quantity']} в інтервалі — {mark}")
    print(f"записано {path}")


if __name__ == "__main__":
    main()
