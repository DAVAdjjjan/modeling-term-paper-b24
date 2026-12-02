"""Підрозділ 4.6. Час обробки події залежно від кількості подій у календарі.

Кількість подій змінюється разом з кількістю роботів; прогін починається з порожньої
ділянки. Запускати на ненавантаженому комп'ютері.
"""

from __future__ import annotations

import gc
import statistics
import time

from qnet import Network, NetworkResult, Simulation
from study.common import Seeds, save
from study.conveyor import ConveyorParameters, build_conveyor

ROBOTS = (5, 10, 20, 40, 80, 160, 320)
LOAD = 0.8
ARRIVALS = 20_000
REPEATS = 3
PENDING_SAMPLES = 100


def network_and_duration(robots: int) -> tuple[Network, float]:
    params = ConveyorParameters(robots=robots, arrival_mean=1 / (LOAD * robots))
    return build_conveyor(params), ARRIVALS * params.arrival_mean


def timed_run(
    network: Network, until: float, calendar: str
) -> tuple[float, Simulation]:
    sim = Simulation(network, seed=Seeds.PERFORMANCE, calendar=calendar)
    gc.collect()
    gc.disable()  # збирання сміття спотворило б виміряний час
    try:
        start = time.perf_counter()
        sim.run(until)
        return time.perf_counter() - start, sim
    finally:
        gc.enable()


def mean_pending_events(network: Network, until: float) -> float:
    sim = Simulation(network, seed=Seeds.PERFORMANCE)
    samples = []
    for k in range(1, PENDING_SAMPLES + 1):
        sim.advance(until * k / PENDING_SAMPLES)
        samples.append(sim.pending_events)
    return statistics.fmean(samples)


def measure(robots: int, calendar: str) -> tuple[dict, NetworkResult]:
    network, until = network_and_duration(robots)
    runs = [timed_run(network, until, calendar) for _ in range(REPEATS)]
    durations, simulations = zip(*runs, strict=True)
    seconds = statistics.median(durations)
    sim = simulations[0]
    row = {
        "robots": robots,
        "calendar": calendar,
        "until": until,
        "events": sim.events_processed,
        "mean_pending": mean_pending_events(network, until),
        "seconds": seconds,
        "microseconds_per_event": 1e6 * seconds / sim.events_processed,
    }
    return row, sim.result()


def compare_calendars(robots: int) -> list[dict]:
    heap, heap_result = measure(robots, "heap")
    scan, scan_result = measure(robots, "scan")
    identical = heap_result == scan_result
    return [row | {"identical": identical} for row in (heap, scan)]


def main() -> None:
    rows = []
    for robots in ROBOTS:
        pair = compare_calendars(robots)
        rows += pair
        for row in pair:
            print(
                f"n = {robots} {row['calendar']}: "
                f"{row['microseconds_per_event']:.2f} мкс на подію"
            )
    path = save(
        "performance",
        {"load": LOAD, "arrivals": ARRIVALS, "repeats": REPEATS, "rows": rows},
    )
    print(f"записано {path}")


if __name__ == "__main__":
    main()
