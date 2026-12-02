"""Модель ділянки: правила руху деталі та похідні характеристики."""

import pytest

from qnet import Simulation
from study.conveyor import ConveyorParameters, Policy, belt, build_conveyor, robot
from study.metrics import Costs, productivity, returns_per_part


def run(**changes):
    network = build_conveyor(ConveyorParameters(**changes))
    return Simulation(network, seed=5).run(until=2_000, warmup=100)


def test_waiting_at_last_robot_removes_returns():
    result = run(policy=Policy.WAIT_AT_LAST)
    assert result.systems[belt(1)].arrivals == 0
    assert result.systems[belt(5)].mean_blocked > 1


def test_waiting_at_first_robot_allows_only_one_return():
    result = run(policy=Policy.WAIT_AT_FIRST)
    assert result.systems[belt(1)].mean_blocked > 0
    assert 0 < returns_per_part(result) < 1


def test_robots_never_refuse_and_all_parts_are_processed():
    for places in (0, 1, 3):
        result = run(places=places)
        assert result.refused == 0
        assert productivity(result) == pytest.approx(4.0, rel=0.03)


def test_first_robots_are_busier():
    result = run()
    loads = [result.systems[robot(i)].utilization for i in range(1, 6)]
    assert loads == sorted(loads, reverse=True)


def test_costs_formula():
    assert Costs(robot=60, place=5, part=20).total(5, 2, 10.0) == 300 + 50 + 200
