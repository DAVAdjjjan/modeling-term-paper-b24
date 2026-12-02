"""Повний факторний експеримент: вирівнювання точності результатів."""

from study import regression
from study.common import RunConditions
from study.variance_tests import cochran_test

SAMPLE = (-2.0, -1.0, 0.0, 1.0, 2.0)
CONDITIONS = RunConditions(until=110, warmup=10, runs=len(SAMPLE))


def test_refinement_extends_only_the_least_precise_experiment(monkeypatch):
    def observe(_plan, experiment, length, _conditions):
        scale = 5 if experiment == 3 else 1
        return [scale * x * 100 / length for x in SAMPLE]

    monkeypatch.setattr(regression, "observe", observe)
    plan = regression.PLANS["main"]
    lengths = [100.0] * 8
    observations = [observe(plan, j, 100.0, CONDITIONS) for j in range(8)]

    refinements = regression.refine(plan, lengths, observations, CONDITIONS)

    assert [r["experiment"] for r in refinements] == [4, 4]
    assert lengths == [100, 100, 100, 400, 100, 100, 100, 100]
    assert cochran_test(observations).homogeneous


def test_homogeneous_results_need_no_refinement():
    observations = [list(SAMPLE) for _ in range(8)]
    lengths = [100.0] * 8
    plan = regression.PLANS["main"]
    assert regression.refine(plan, lengths, observations, CONDITIONS) == []
    assert lengths == [100.0] * 8
