"""Пробні запуски для пропозицій розділу 5 зі спільними випадковими числами."""

from __future__ import annotations

from dataclasses import asdict

from qnet import NetworkResult, estimate, summarize, system_metric
from study.common import Seeds, estimate_record, load_conditions, save
from study.conveyor import ConveyorParameters, robot
from study.metrics import COSTS, conveyor_summary, simulate, time_on_site

BASE_LABEL = "базовий варіант"
VARIANTS: dict[str, ConveyorParameters] = {
    BASE_LABEL: ConveyorParameters(),
    "шостий робот": ConveyorParameters(robots=6),
    "швидша стрічка (0,4 хв)": ConveyorParameters(travel=0.4),
    "шостий робот і швидша стрічка": ConveyorParameters(robots=6, travel=0.4),
}


def describe(
    params: ConveyorParameters, results: list[NetworkResult], base: list[NetworkResult]
) -> dict:
    summary = conveyor_summary(results)
    differences = [
        time_on_site(r) - time_on_site(b) for r, b in zip(results, base, strict=True)
    ]
    parts = summary["parts_on_site"]["mean"]
    return summary | {
        "parameters": asdict(params),
        "time_difference": estimate_record(estimate(differences)),
        "utilization": [
            summarize(results, system_metric(robot(i), "utilization")).mean
            for i in range(1, params.robots + 1)
        ],
        "cost": COSTS.total(params.robots, params.places, parts),
    }


def main() -> None:
    conditions = load_conditions()
    results = {
        name: simulate(params, conditions, Seeds.PROPOSALS)
        for name, params in VARIANTS.items()
    }
    variants = {
        name: describe(params, results[name], results[BASE_LABEL])
        for name, params in VARIANTS.items()
    }
    for name, v in variants.items():
        print(f"{name}: W = {v['time_on_site']['mean']:.3f} хв, C = {v['cost']:.1f}")
    path = save("proposals", {"conditions": asdict(conditions), "variants": variants})
    print(f"записано {path}")


if __name__ == "__main__":
    main()
