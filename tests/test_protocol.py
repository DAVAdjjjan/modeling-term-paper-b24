"""Протокол подій Петрі-об'єктної моделі мережі масового обслуговування."""

import math

import pytest

from builders import route, source, system
from petri import Phase
from qnet import Network, Simulation, load_network
from study.common import MODELS
from study.protocol import blocking_protocol, time_condition_protocol


def record(network: Network, until: float) -> list:
    events = []
    Simulation(network, seed=1, trace=events.append).advance(until)
    return events


def test_blocked_request_leaves_only_after_device_is_released():
    network = load_network(MODELS / "trace_blocking.toml")
    events = [e for e in record(network, 4) if e.time == 4]
    labels = [(e.phase, e.owner, e.transition) for e in events]
    released = labels.index((Phase.START, "Розгалуження D2", "→ out"))
    passed = labels.index((Phase.START, "Розгалуження D1", "→ D2"))
    assert released < passed
    assert (Phase.START, "D1", "Обробка") in labels[passed:]


def test_blocking_protocol_matches_manual_calculation():
    """D2 обробляє запити на [1; 4) і [4; 7); D1 утримує запит на [2; 4) і з 5."""
    rows = {row["time"]: row for row in blocking_protocol()}
    held = {t: row["marking"]["D1.Оброблено"] for t, row in rows.items()}
    waiting = {t: row["marking"]["D1.Вхід"] for t, row in rows.items()}
    assert held == {0: 0, 1: 0, 2: 1, 3: 1, 4: 0, 5: 1, 6: 1}
    assert waiting == {0: 0, 1: 0, 2: 1, 3: 2, 4: 2, 5: 3, 6: 4}
    assert rows[4]["exits"] == {"S": 5, "D1": 5, "D2": 7}
    assert math.isinf(rows[5]["exits"]["D1"])


def test_time_condition_protocol_stops_and_resumes_arrivals():
    rows = {row["time"]: row for row in time_condition_protocol()}
    assert math.isinf(rows[2]["next_arrival"])
    assert rows[2]["blocked_attempts"] == 1
    assert rows[4.5]["events"] == ["S → D"]
    assert rows[4.5]["next_arrival"] == 5.5


def test_next_exit_is_the_earliest_of_all_channels():
    network = Network(
        "два канали",
        (source("S", 1, route("D")),),
        (system("D", 5, route(), channels=2),),
    )
    sim = Simulation(network)
    sim.advance(2)
    assert sim.next_exit("D") == 5


def test_time_condition_blocks_device():
    """D1 не може передати запит до D2 на інтервалі [0,5; 3)."""
    network = Network(
        "блокування пристрою за часом",
        (source("S", 10, route("D1")),),
        (
            system("D1", 0.5, route("D2", blocked_if="t >= 0.5 and t < 3")),
            system("D2", 0.5, route()),
        ),
    )
    passed = [
        e.time
        for e in record(network, 4)
        if e.owner == "Розгалуження D1" and e.phase is Phase.START
    ]
    assert passed == [3]


def test_warmup_reset_while_device_is_blocked():
    network = load_network(MODELS / "trace_blocking.toml")
    result = Simulation(network, seed=1).run(until=4, warmup=3)
    d1 = result.systems["D1"]
    assert d1.mean_blocked == pytest.approx(1.0)
    assert (d1.processed, d1.blocked_attempts) == (1, 0)
