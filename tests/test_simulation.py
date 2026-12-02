"""Мережа масового обслуговування, сконструйована з Петрі-об'єктів."""

import pytest

from builders import route, source, system
from qnet import (
    Exponential,
    Network,
    Route,
    ServiceSystem,
    Simulation,
    Source,
    load_network,
)
from study.common import MODELS


def test_blocking_after_service_holds_request_in_device():
    """t=1 запит 1 переходить у D2 (до t=4); t=2 D1 завершує запит 2, але D2
    зайнятий — D1 утримує запит до t=4, запити 3 і 4 стають у чергу; t=4 запит 1
    виходить, запит 2 переходить у D2, D1 бере запит 3, запит 5 стає в чергу.
    """
    result = Simulation(load_network(MODELS / "trace_blocking.toml")).run(until=4.5)
    d1, d2 = result.systems["D1"], result.systems["D2"]
    assert result.exited == 1
    assert d1.blocked_attempts == 1
    assert d1.mean_blocked == pytest.approx(2 / 4.5)
    assert d1.mean_busy == pytest.approx(2.5 / 4.5)
    assert d1.mean_queue == pytest.approx(4 / 4.5)
    assert d1.max_queue == 2
    assert d2.mean_busy == pytest.approx(3.5 / 4.5)
    assert d2.refusals == 0


def test_blocked_source_stops_arrivals():
    """Запити входять у моменти 0, 2.5 і 5; спроби в моменти 1 і 3.5 заблоковані."""
    network = Network(
        "блокування джерела",
        (source("S", 1, route("D", blocked_if="free(D) == 0")),),
        (system("D", 2.5, route(), capacity=0),),
    )
    result = Simulation(network).run(until=5.5)
    s = result.sources["S"]
    assert s.generated == 3
    assert s.blocked_attempts == 2
    assert s.blocked_share == pytest.approx(3 / 5.5)
    assert result.systems["D"].refusals == 0


def test_requests_wait_on_belt_until_device_is_free():
    """Кожна деталь, крім першої, один раз застає D зайнятим і чекає на стрічці."""
    network = Network(
        "стрічка",
        (source("S", 1, route("C")),),
        (
            system(
                "C", 0.5, route("D", blocked_if="free(D) == 0"), channels=float("inf")
            ),
            system("D", 3, route(), capacity=0),
        ),
    )
    result = Simulation(network).run(until=20)
    assert result.systems["C"].blocked_attempts == 19
    assert result.systems["D"].refusals == 0
    assert result.exited == 6


def test_blocking_with_several_devices():
    network = Network(
        "кілька пристроїв",
        (source("S", 0.5, route("D1")),),
        (
            system("D1", 1, route("D2", blocked_if="free(D2) == 0"), channels=2),
            system("D2", 2, route(), capacity=0),
        ),
    )
    result = Simulation(network).run(until=100)
    d1, d2 = result.systems["D1"], result.systems["D2"]
    assert d2.refusals == 0
    assert d1.mean_blocked > 1
    assert result.throughput == pytest.approx(0.5, abs=0.02)


@pytest.mark.parametrize("condition", ["t < 2.5", "t <= 2.5"])
def test_time_condition_reopens_route_without_other_events(condition):
    network = Network(
        "блокування за часом",
        (source("S", 1, route("D", blocked_if=condition)),),
        (system("D", 0.1, route()),),
    )
    result = Simulation(network).run(until=10)
    assert result.sources["S"].generated == 8
    assert result.sources["S"].blocked_share == pytest.approx(0.25)


def test_priority_routing_overflows_to_second_system():
    """Запит іде до A (вищий пріоритет), а якщо A зайнятий — до B."""
    network = Network(
        "пріоритет",
        (
            source(
                "S",
                1,
                route("A", priority=2, blocked_if="free(A) == 0"),
                route("B", priority=1),
            ),
        ),
        (system("A", 1.5, route(), capacity=0), system("B", 1.5, route(), capacity=0)),
    )
    result = Simulation(network).run(until=10)
    assert result.systems["A"].arrivals == 6
    assert result.systems["B"].arrivals == 5
    assert result.refused == 0


def test_probability_routing_ignores_blocked_routes():
    network = Network(
        "ймовірності",
        (
            source(
                "S",
                1,
                route("A", probability=0.5, blocked_if="busy(A) >= 0"),
                route("B", probability=0.5),
            ),
        ),
        (system("A", 0.5, route()), system("B", 0.5, route())),
    )
    result = Simulation(network, seed=1).run(until=100)
    assert result.systems["A"].arrivals == 0
    assert result.systems["B"].arrivals == 101


def test_refusal_when_queue_is_full():
    network = Network(
        "відмови",
        (source("S", 1, route("D")),),
        (system("D", 2.4, route(), capacity=1),),
    )
    sim = Simulation(network)
    result = sim.run(until=10)
    d = result.systems["D"]
    assert d.arrivals == 11
    assert d.refusals == d.arrivals - d.processed - sim.inside("D")
    assert result.refused == d.refusals


def test_warmup_resets_statistics_but_keeps_state():
    network = Network(
        "стан", (source("S", 1, route("D")),), (system("D", 0.5, route()),)
    )
    result = Simulation(network).run(until=10.25, warmup=5.25)
    assert result.duration == pytest.approx(5.0)
    assert result.exited == 5
    assert result.systems["D"].mean_busy == pytest.approx(0.5)


def test_advancing_in_parts_matches_single_run():
    network = Network(
        "M/M/1",
        (Source("S", Exponential(2.0), [Route("D")]),),
        (ServiceSystem("D", Exponential(1.0), [Route("out")]),),
    )
    whole = Simulation(network, seed=3).run(until=500)
    parts = Simulation(network, seed=3)
    for moment in (100, 250, 500):
        parts.advance(moment)
    assert parts.result() == whole


def test_time_cannot_go_backwards():
    sim = Simulation(
        Network("n", (source("S", 1, route("D")),), (system("D", 1, route()),))
    )
    sim.advance(5)
    with pytest.raises(ValueError):
        sim.advance(3)


def test_mm1_agrees_with_theory():
    """M/M/1 з λ = 0,5 і μ = 1: L = ρ/(1 − ρ) = 1, W = 1/(μ − λ) = 2."""
    network = Network(
        "M/M/1",
        (Source("S", Exponential(2.0), [Route("D")]),),
        (ServiceSystem("D", Exponential(1.0), [Route("out")]),),
    )
    result = Simulation(network, seed=11).run(until=200_000, warmup=1_000)
    assert result.mean_inside == pytest.approx(1.0, rel=0.05)
    assert result.mean_time_inside == pytest.approx(2.0, rel=0.05)


def test_probability_routing_follows_given_probabilities():
    network = Network(
        "ймовірності",
        (source("S", 1, route("A", probability=0.2), route("B", probability=0.8)),),
        (system("A", 0.5, route()), system("B", 0.5, route())),
    )
    result = Simulation(network, seed=1).run(until=10_000)
    assert result.systems["A"].arrivals / 10_000 == pytest.approx(0.2, abs=0.02)


def test_multichannel_system_with_queue():
    """Обробка 9,5: запити 0 і 1 обробляються, запит 2 чекає до 9,5, запити 3-9
    отримують відмову, запит 10 займає місце в черзі."""
    network = Network(
        "c = 2, max = 1",
        (source("S", 1, route("D")),),
        (system("D", 9.5, route(), channels=2, capacity=1),),
    )
    result = Simulation(network, seed=1).run(until=10.4)
    d = result.systems["D"]
    assert (d.arrivals, d.processed, d.max_queue) == (11, 1, 1)
    assert d.refusals == 7
    assert d.refusal_probability == pytest.approx(7 / 11)
    assert result.refusal_probability == pytest.approx(7 / 8)
    assert d.utilization == pytest.approx((10.4 + 9.4) / (2 * 10.4))
    assert d.mean_wait == pytest.approx((7.5 + 0.4) / 4)


def test_partly_blocked_group_counts_only_those_who_stay():
    """Два пристрої завершують обробку одночасно, а місце попереду одне."""
    network = Network(
        "одночасний вихід",
        (
            source("S1", 100, route("D1")),
            source("S2", 100, route("D1")),
        ),
        (
            system("D1", 1, route("D2", blocked_if="free(D2) == 0"), channels=2),
            system("D2", 5, route(), capacity=0),
        ),
    )
    result = Simulation(network, seed=1).run(until=3)
    d1 = result.systems["D1"]
    assert (d1.processed, d1.blocked_attempts) == (1, 1)
    assert result.mean_inside == pytest.approx(2.0)
    assert d1.blocked_share == pytest.approx(2 / (2 * 3))


@pytest.mark.parametrize(
    "condition",
    ["busy(D2) == 1", "busy(D2) + blocked(D2) == 1", "inside(D2) == 1"],
)
def test_conditions_do_not_see_request_between_service_and_exit(condition):
    """D2 ніколи не блокується, тож ці умови тотожні free(D2) == 0."""

    def simulate(blocked_if: str):
        network = Network(
            "тандем",
            (source("S", 1, route("D1")),),
            (
                system("D1", 0.8, route("D2", blocked_if=blocked_if)),
                system("D2", 1.3, route(), capacity=0),
            ),
        )
        return Simulation(network, seed=1).run(until=1_000)

    result = simulate(condition)
    assert result == simulate("free(D2) == 0")
    assert result.refused == 0


def test_request_becomes_blocked_after_its_routes_are_checked():
    """D утримує запит з моменту 1, і лише тоді маршрут від V відкривається."""
    network = Network(
        "стан блокування",
        (
            source("S", 100, route("D")),
            source("V", 100, route("out", blocked_if="blocked(D) == 0")),
        ),
        (system("D", 1, route(blocked_if="t < 5")),),
    )
    sim = Simulation(network, seed=1)
    sim.advance(0.5)
    assert sim.result().sources["V"].generated == 0
    sim.advance(1)
    assert sim.result().sources["V"].generated == 1


def test_observer_sees_blocked_request_as_blocked():
    states = []
    Simulation(
        load_network(MODELS / "trace_blocking.toml"),
        observer=lambda sim, time: states.append((time, sim.blocked("D1"))),
    ).advance(2)
    assert states[-1] == (2.0, 1)


def test_blocked_attempt_counts_even_if_request_leaves_at_the_same_moment():
    """t=1: запит у D заблоковано, бо E порожня; V чекає саме цього й переходить до E,
    після чого запит із D виходить у той самий момент."""
    network = Network(
        name="blocked within a moment",
        sources=(
            source("S", 100, route("D")),
            source("V", 100, route("E", blocked_if="blocked(D) == 0")),
        ),
        systems=(
            system("D", 1, route(blocked_if="inside(E) == 0")),
            system("E", 5, route()),
        ),
    )
    result = Simulation(network, seed=1).run(until=2)
    assert result.exited == 1
    assert result.systems["D"].blocked_attempts == 1
    assert result.systems["D"].mean_blocked == 0
