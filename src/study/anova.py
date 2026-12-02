"""Підрозділ 4.3. Дисперсійний аналіз впливу правила руху деталі."""

from __future__ import annotations

from dataclasses import asdict

from study.common import Seeds, load_conditions, save
from study.conveyor import ConveyorParameters, Policy
from study.metrics import productivity, simulate, time_on_site
from study.variance_tests import (
    AnovaResult,
    PairComparison,
    WelchResult,
    cochran_test,
    one_way_anova,
    pairwise_welch,
    welch_anova,
)

LEVELS = (Policy.CIRCULATE, Policy.WAIT_AT_LAST, Policy.WAIT_AT_FIRST)
RESPONSES = {"time_on_site": time_on_site, "productivity": productivity}


def analyse(groups: dict[str, list[float]]) -> dict:
    values = list(groups.values())
    homogeneity = cochran_test(values)
    pairs = pairwise_welch(groups)
    return {
        "overall": _with_verdict(one_way_anova(values)),
        "homogeneity": asdict(homogeneity) | {"homogeneous": homogeneity.homogeneous},
        "welch": _with_verdict(welch_anova(values)),
        "pairs": {f"{a}|{b}": _with_verdict(pair) for (a, b), pair in pairs.items()},
        "observations": groups,
    }


def _with_verdict(result: AnovaResult | WelchResult | PairComparison) -> dict:
    return asdict(result) | {"significant": result.significant}


def main() -> None:
    conditions = load_conditions()
    results = {
        policy.value: simulate(
            ConveyorParameters(policy=policy), conditions, Seeds.ANOVA + k
        )
        for k, policy in enumerate(LEVELS)
    }
    responses = {}
    for name, metric in RESPONSES.items():
        groups = {level: [metric(r) for r in runs] for level, runs in results.items()}
        responses[name] = analyse(groups)
        overall = responses[name]["overall"]
        print(f"{name}: F = {overall['f']:.2f}, F_кр = {overall['f_critical']:.2f}")
    path = save(
        "anova",
        {
            "conditions": asdict(conditions),
            "levels": [policy.value for policy in LEVELS],
            "responses": responses,
        },
    )
    print(f"записано {path}")


if __name__ == "__main__":
    main()
