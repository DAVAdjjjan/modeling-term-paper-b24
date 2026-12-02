"""Підрозділ 4.5. Кількість роботів і місць очікування з найменшими витратами.

Варіанти з n ≤ λ/μ не імітуються: роботи не встигають обробляти потік.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from itertools import product

from qnet import summarize
from study.common import RunConditions, Seeds, estimate_record, load_conditions, save
from study.conveyor import ConveyorParameters
from study.metrics import COSTS, parts_on_site, productivity, simulate, time_on_site

ROBOTS = range(4, 10)
PLACES = range(0, 4)
BASE = ConveyorParameters()
OFFERED_LOAD = BASE.service_mean / BASE.arrival_mean


def evaluate(robots: int, places: int, conditions: RunConditions) -> dict:
    variant = {"robots": robots, "places": places}
    if robots <= OFFERED_LOAD:
        return variant | {"feasible": False}
    params = replace(BASE, robots=robots, places=places)
    seed = Seeds.OPTIMIZATION + 10 * robots + places
    results = simulate(params, conditions, seed)
    parts = summarize(results, parts_on_site)
    return variant | {
        "feasible": True,
        "parts_on_site": estimate_record(parts),
        "time_on_site": estimate_record(summarize(results, time_on_site)),
        "productivity": estimate_record(summarize(results, productivity)),
        "cost": COSTS.total(robots, places, parts.mean),
        "cost_half_width": COSTS.part * parts.half_width,
    }


def main() -> None:
    conditions = load_conditions()
    variants = []
    for robots, places in product(ROBOTS, PLACES):
        variant = evaluate(robots, places, conditions)
        variants.append(variant)
        print(f"n = {robots}, m = {places}: C = {variant.get('cost', '—')}")
    best = min((v for v in variants if v["feasible"]), key=lambda v: v["cost"])
    path = save(
        "optimization",
        {
            "conditions": asdict(conditions),
            "costs": asdict(COSTS),
            "offered_load": OFFERED_LOAD,
            "variants": variants,
            "best": best,
        },
    )
    print(f"найменші витрати: n = {best['robots']}, m = {best['places']}; {path}")


if __name__ == "__main__":
    main()
