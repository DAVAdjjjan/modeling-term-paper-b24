import pickle

import pytest

from qnet.conditions import (
    STATE_FUNCTIONS,
    ConditionError,
    NetworkState,
    parse_condition,
)


class FakeState:
    def __init__(self, **values):
        self.values = values

    def _get(self, kind, system):
        return self.values[f"{kind}:{system}"]

    def queue(self, system):
        return self._get("queue", system)

    def capacity(self, system):
        return self._get("capacity", system)

    def busy(self, system):
        return self._get("busy", system)

    def blocked(self, system):
        return self._get("blocked", system)

    def free(self, system):
        return self._get("free", system)

    def inside(self, system):
        return self._get("inside", system)


def test_state_functions_match_protocol():
    protocol_methods = {name for name in vars(NetworkState) if not name.startswith("_")}
    assert set(STATE_FUNCTIONS) == protocol_methods


def test_queue_comparison_with_capacity():
    condition = parse_condition("queue(D1) < capacity(D1)")
    assert condition.systems == {"D1"}
    assert condition.time_points == ()
    assert condition.holds(FakeState(**{"queue:D1": 0, "capacity:D1": 1}), 0.0)
    assert not condition.holds(FakeState(**{"queue:D1": 1, "capacity:D1": 1}), 0.0)


def test_boolean_logic_arithmetic_and_time():
    condition = parse_condition("busy('A') + blocked(A) >= 2 or not t < 480")
    assert condition.time_points == (480.0,)
    state = FakeState(**{"busy:A": 1, "blocked:A": 0})
    assert not condition.holds(state, 100.0)
    assert condition.holds(state, 500.0)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("queue(A) != 5", False),
        ("queue(A) % 2 == 1", True),
        ("-queue(A) < -4", True),
        ("queue(A) * 2 - 1 == 9", True),
        ("queue(A) > 4 and queue(A) > 5", False),
    ],
)
def test_operators(text, expected):
    assert parse_condition(text).holds(FakeState(**{"queue:A": 5}), 0.0) is expected


def test_chained_comparisons_with_time_and_state():
    assert parse_condition("100 <= t < 200").time_points == (100.0, 200.0)
    condition = parse_condition("0 < queue(Q) <= 3")
    assert condition.holds(FakeState(**{"queue:Q": 3}), 0.0)
    assert not condition.holds(FakeState(**{"queue:Q": 4}), 0.0)


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os').system('ls')",
        "queue(D1).real > 0",
        "length(D1) > 0",
        "queue(D1, D2) > 0",
        "queue(1) > 0",
        "[1, 2]",
        "queue(D1) <",
        "t % 480 < 60",
        "t < queue(D1)",
        "t",
    ],
)
def test_rejects_unsafe_or_malformed_expressions(text):
    with pytest.raises(ConditionError):
        parse_condition(text)


def test_division_by_zero_reports_condition():
    condition = parse_condition("queue(A) / busy(A) > 1")
    with pytest.raises(ConditionError, match="ділення на нуль"):
        condition.holds(FakeState(**{"queue:A": 1, "busy:A": 0}), 0.0)


def test_condition_survives_pickling():
    condition = parse_condition("free(D2) == 0")
    restored = pickle.loads(pickle.dumps(condition))
    assert restored == condition
    assert restored.holds(FakeState(**{"free:D2": 0}), 0.0)
