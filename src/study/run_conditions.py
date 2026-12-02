"""Підрозділ 4.2. Тривалість прогону, перехідний період і кількість прогонів."""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable
from dataclasses import asdict
from functools import partial

from qnet import Network, Simulation, spawn_seeds, summarize
from study.common import RunConditions, Seeds, parallel_map, round_up, save
from study.conveyor import ConveyorParameters, Policy, build_conveyor
from study.metrics import simulate, time_on_site
from study.regression import PLANS, heaviest_parameters

PILOT_RUNS = 6
PILOT_HORIZON = 60_000.0
PILOT_STEP = 50.0
RELATIVE_ACCURACY = 0.05  # частка середнього
OBSERVATION_ROUNDING = 1000.0

ENSEMBLE_RUNS = 5000
ENSEMBLE_HORIZON = 600.0
ENSEMBLE_STEP = 2.0
STEADY_SHARE = 0.95
WARMUP_MARGIN = 2.0
WARMUP_ROUNDING = 50.0

REPLICATION_PILOTS = 100
REPLICATION_ACCURACY = 0.05  # хв
CONFIDENCE = 0.95

HEAVY_VARIANTS = {
    "найбільше навантаження основного плану 2^3": heaviest_parameters(PLANS["main"]),
    "найбільше навантаження першого плану 2^3": heaviest_parameters(PLANS["wide"]),
    "п'ять роботів без місць очікування": ConveyorParameters(places=0),
    "очікування біля останнього робота": ConveyorParameters(policy=Policy.WAIT_AT_LAST),
    "очікування біля першого робота": ConveyorParameters(policy=Policy.WAIT_AT_FIRST),
}
"""Варіанти, у яких перехідний період найдовший."""


def time_grid(step: float, horizon: float) -> list[float]:
    return [step * k for k in range(1, round(horizon / step) + 1)]


def pilot_runs() -> dict:
    times = time_grid(PILOT_STEP, PILOT_HORIZON)
    seeds = spawn_seeds(Seeds.PILOT, PILOT_RUNS)
    curves = parallel_map(partial(_running_time_on_site, times), seeds)
    final_mean = statistics.fmean(curve[-1] for curve in curves)
    epsilon = RELATIVE_ACCURACY * final_mean
    return {
        "runs": PILOT_RUNS,
        "horizon": PILOT_HORIZON,
        "times": times,
        "curves": curves,
        "final_mean": final_mean,
        "epsilon": epsilon,
        "T": run_length(curves, times, epsilon),
    }


def _running_time_on_site(times: list[float], seed: int) -> list[float]:
    sim = Simulation(build_conveyor(), seed=seed)
    return _sample(sim, times, lambda s: time_on_site(s.result()))


def _sample(
    sim: Simulation, times: list[float], read: Callable[[Simulation], float]
) -> list[float]:
    values = []
    for t in times:
        sim.advance(t)
        values.append(read(sim))
    return values


def run_length(curves: list[list[float]], times: list[float], epsilon: float) -> float:
    """Момент, після якого всі різниці менші за ε (формула 3.1 посібника)."""
    settled = 0
    for k, values in enumerate(zip(*curves, strict=True)):
        if max(values) - min(values) >= epsilon:
            settled = k + 1
    if settled == len(times):
        raise RuntimeError("різниці не стабілізувалися: збільште PILOT_HORIZON")
    return times[settled]


def ensemble_occupancy(params: ConveyorParameters) -> dict:
    """Середня за прогонами кількість деталей N(t), починаючи з порожньої ділянки."""
    times = [0.0, *time_grid(ENSEMBLE_STEP, ENSEMBLE_HORIZON)]
    mean = _mean_occupancy(params, times)
    steady = steady_occupancy(mean)
    return {
        "runs": ENSEMBLE_RUNS,
        "steady_share": STEADY_SHARE,
        "times": times,
        "mean": mean,
        "steady": steady,
        "reached": _first_moment_at(STEADY_SHARE * steady, times, mean),
    }


def _mean_occupancy(params: ConveyorParameters, times: list[float]) -> list[float]:
    job = partial(_occupancy, build_conveyor(params), times)
    curves = parallel_map(job, spawn_seeds(Seeds.ENSEMBLE, ENSEMBLE_RUNS))
    return [statistics.fmean(values) for values in zip(*curves, strict=True)]


def _occupancy(network: Network, times: list[float], seed: int) -> list[float]:
    sim = Simulation(network, seed=seed)
    return _sample(sim, times, lambda s: s.requests_inside)


def steady_occupancy(mean: list[float]) -> float:
    """Середнє за другу половину; її дві частини не мають помітно різнитися."""
    quarter = len(mean) // 4
    third_quarter = statistics.fmean(mean[2 * quarter : 3 * quarter])
    last_quarter = statistics.fmean(mean[3 * quarter :])
    if abs(last_quarter - third_quarter) > (1 - STEADY_SHARE) * last_quarter:
        raise RuntimeError("N(t) ще не стала: збільште ENSEMBLE_HORIZON")
    return statistics.fmean(mean[2 * quarter :])


def _first_moment_at(level: float, times: list[float], mean: list[float]) -> float:
    return next(t for t, value in zip(times, mean, strict=True) if value >= level)


def replications_needed(until: float, warmup: float) -> dict:
    """Кількість прогонів за нерівністю Чебишева (формула 3.4 посібника)."""
    pilot = RunConditions(until, warmup, runs=REPLICATION_PILOTS)
    results = simulate(ConveyorParameters(), pilot, Seeds.REPLICATION_PILOT)
    sigma = summarize(results, time_on_site).std
    return {
        "pilot_runs": REPLICATION_PILOTS,
        "sigma": sigma,
        "epsilon": REPLICATION_ACCURACY,
        "p": math.ceil(sigma**2 / (REPLICATION_ACCURACY**2 * (1 - CONFIDENCE))),
    }


def choose_conditions() -> dict:
    pilot = pilot_runs()
    ensemble = ensemble_occupancy(ConveyorParameters())
    heavy = [
        {"label": label, "reached": ensemble_occupancy(params)["reached"]}
        for label, params in HEAVY_VARIANTS.items()
    ]
    slowest = max(v["reached"] for v in (ensemble, *heavy))
    warmup = round_up(WARMUP_MARGIN * slowest, WARMUP_ROUNDING)
    until = warmup + round_up(pilot["T"], OBSERVATION_ROUNDING)
    replications = replications_needed(until, warmup)
    return {
        "pilot": pilot,
        "ensemble": ensemble,
        "heavy": heavy,
        "replications": replications,
        "chosen": asdict(RunConditions(until, warmup, runs=replications["p"])),
    }


def main() -> None:
    data = choose_conditions()
    path = save("conditions", data)
    print(f"ε = {data['pilot']['epsilon']:.3f} хв, T = {data['pilot']['T']:g} хв")
    for variant in ({"label": "базовий варіант"} | data["ensemble"], *data["heavy"]):
        print(f"{variant['label']}: сталий стан за {variant['reached']:g} хв")
    print(f"σ = {data['replications']['sigma']:.4f} хв; обрано {data['chosen']}")
    print(f"записано {path}")


if __name__ == "__main__":
    main()
