"""Підрозділ 4.4. Повний факторний експеримент 2³ і рівняння регресії.

План ``wide`` має широкі інтервали факторів і однакову тривалість прогонів. У плані
``main`` інтервали вужчі, а тривалість прогонів дібрано так, щоб точність була однакова.
"""

from __future__ import annotations

import argparse
import statistics
from dataclasses import asdict, dataclass, replace
from functools import partial

from qnet import Simulation, spawn_seeds
from study.common import (
    RunConditions,
    Seeds,
    load_conditions,
    parallel_map,
    round_up,
    save,
)
from study.conveyor import ConveyorParameters, build_conveyor
from study.factorial import (
    FactorialResult,
    Term,
    factor_levels,
    full_factorial,
    natural_coefficients,
)
from study.metrics import simulate, time_on_site
from study.variance_tests import cochran_test

PILOT_RUNS = 10
BATCH_LENGTH = 1000.0
LENGTH_ROUNDING = 1000.0
PILOT_SEED_OFFSET = 50


@dataclass(frozen=True)
class Factor:
    symbol: str
    low: float
    high: float

    @property
    def center(self) -> float:
        return (self.low + self.high) / 2

    @property
    def half_range(self) -> float:
        return (self.high - self.low) / 2

    def natural(self, level: int) -> float:
        return self.high if level > 0 else self.low

    def describe(self) -> dict:
        return asdict(self) | {"center": self.center, "half_range": self.half_range}


@dataclass(frozen=True)
class Plan:
    arrival_rate: Factor
    places: Factor
    travel: Factor
    equal_precision: bool
    result_name: str
    seed: int

    @property
    def factors(self) -> tuple[Factor, ...]:
        return self.arrival_rate, self.places, self.travel


PLANS = {
    "wide": Plan(
        arrival_rate=Factor("X1", 3.5, 4.5),
        places=Factor("X2", 1, 3),
        travel=Factor("X3", 0.3, 0.7),
        equal_precision=False,
        result_name="regression_wide",
        seed=Seeds.REGRESSION_WIDE,
    ),
    "main": Plan(
        arrival_rate=Factor("X1", 3.8, 4.2),
        places=Factor("X2", 1, 2),
        travel=Factor("X3", 0.4, 0.6),
        equal_precision=True,
        result_name="regression",
        seed=Seeds.REGRESSION_MAIN,
    ),
}


def parameters(plan: Plan, levels: list[int]) -> ConveyorParameters:
    rate_level, places_level, travel_level = levels
    return ConveyorParameters(
        arrival_mean=1 / plan.arrival_rate.natural(rate_level),
        places=int(plan.places.natural(places_level)),
        travel=plan.travel.natural(travel_level),
    )


def heaviest_parameters(plan: Plan) -> ConveyorParameters:
    """Найчастіші надходження, найменше місць, найповільніша стрічка."""
    return parameters(plan, [1, -1, 1])


def batch_means(
    params: ConveyorParameters, conditions: RunConditions, seed: int
) -> list[float]:
    """Значення відгуку на послідовних інтервалах тривалістю BATCH_LENGTH."""
    sim = Simulation(build_conveyor(params), seed=seed)
    sim.advance(conditions.warmup)
    values = []
    for k in range(1, round(conditions.observation / BATCH_LENGTH) + 1):
        sim.reset_statistics()
        sim.advance(conditions.warmup + k * BATCH_LENGTH)
        values.append(time_on_site(sim.result()))
    return values


def variance_rate(
    params: ConveyorParameters, conditions: RunConditions, seed: int
) -> float:
    """Дисперсія відгуку на одиницю часу за методом групових середніх.

    Дисперсія середнього за достатньо довгу групу обернено пропорційна її тривалості.
    """
    job = partial(batch_means, params, conditions)
    groups = parallel_map(job, spawn_seeds(seed, PILOT_RUNS))
    values = [value for group in groups for value in group]
    return statistics.variance(values) * BATCH_LENGTH


def observation_lengths(
    plan: Plan, rows: list[list[int]], conditions: RunConditions
) -> list[float]:
    if not plan.equal_precision:
        return [conditions.observation] * len(rows)
    first_seed = plan.seed + PILOT_SEED_OFFSET
    rates = [
        variance_rate(parameters(plan, levels), conditions, first_seed + j)
        for j, levels in enumerate(rows)
    ]
    return [
        round_up(conditions.observation * rate / min(rates), LENGTH_ROUNDING)
        for rate in rates
    ]


def observe(
    plan: Plan, experiment: int, length: float, conditions: RunConditions
) -> list[float]:
    """Прогони з тим самим зерном і більшою тривалістю продовжують попередні."""
    levels = factor_levels(len(plan.factors))[experiment]
    longer = replace(conditions, until=conditions.warmup + length)
    results = simulate(parameters(plan, levels), longer, plan.seed + experiment)
    values = [time_on_site(r) for r in results]
    mean = statistics.fmean(values)
    print(f"експеримент {experiment + 1}: {levels}, {length:g} хв → W = {mean:.4f}")
    return values


def refine(
    plan: Plan,
    lengths: list[float],
    observations: list[list[float]],
    conditions: RunConditions,
) -> list[dict]:
    """Доки критерій Кохрена не виконується, вдвічі продовжує прогони найменш точного
    експерименту."""
    refinements = []
    while not (homogeneity := cochran_test(observations)).homogeneous:
        variances = [statistics.variance(values) for values in observations]
        worst = variances.index(max(variances))
        lengths[worst] *= 2
        observations[worst] = observe(plan, worst, lengths[worst], conditions)
        refinements.append(
            {
                "experiment": worst + 1,
                "cochran_g": homogeneity.g,
                "length": lengths[worst],
            }
        )
    return refinements


def natural_equation(plan: Plan, analysis: FactorialResult) -> dict[str, float]:
    """Коефіцієнти рівняння в натуральних змінних; незначущі вилучено."""
    kept = [
        b if keep else 0.0
        for b, keep in zip(analysis.coefficients, analysis.significant, strict=True)
    ]
    coefficients = natural_coefficients(
        kept,
        analysis.terms,
        [f.center for f in plan.factors],
        [f.half_range for f in plan.factors],
    )
    return {_term_key(term): value for term, value in coefficients.items()}


def _term_key(term: Term) -> str:
    """Добуток X1·X2 записується як "0+1", вільний член — як "const"."""
    return "+".join(str(i) for i in term) or "const"


def run_plan(plan: Plan, conditions: RunConditions) -> dict:
    rows = factor_levels(len(plan.factors))
    lengths = observation_lengths(plan, rows, conditions)
    observations = [
        observe(plan, j, length, conditions) for j, length in enumerate(lengths)
    ]
    refinements = (
        refine(plan, lengths, observations, conditions) if plan.equal_precision else []
    )
    analysis = full_factorial(observations)
    return {
        "conditions": asdict(conditions),
        "observation_lengths": lengths,
        "pilot_runs": PILOT_RUNS if plan.equal_precision else 0,
        "refinements": refinements,
        "factors": [f.describe() for f in plan.factors],
        "levels": rows,
        "observations": observations,
        "analysis": asdict(analysis)
        | {
            "reproducible": analysis.reproducible,
            "adequate": analysis.adequate,
            "significant": analysis.significant,
            "coefficient_std": analysis.coefficient_std,
        },
        "natural": natural_equation(plan, analysis),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Повний факторний експеримент 2³")
    parser.add_argument("plan", nargs="?", default="main", choices=sorted(PLANS))
    plan = PLANS[parser.parse_args().plan]
    data = run_plan(plan, load_conditions())
    path = save(plan.result_name, data)
    analysis = data["analysis"]
    print(
        f"G = {analysis['cochran_g']:.4f} (G_кр {analysis['cochran_critical']:.4f}); "
        f"значущі {analysis['significant']}; записано {path}"
    )


if __name__ == "__main__":
    main()
