from pathlib import Path

import pytest

from qnet import NetworkError, Simulation, load_network, network_from_dict
from study.conveyor import build_conveyor

MODELS = Path(__file__).parents[1] / "models"


def test_conveyor_file_matches_parametric_model():
    from_file = Simulation(load_network(MODELS / "conveyor.toml"), seed=3).run(300)
    from_code = Simulation(build_conveyor(), seed=3).run(300)
    assert from_file == from_code


def test_all_model_files_load():
    for path in MODELS.glob("*.toml"):
        assert load_network(path).systems


def _minimal(**system_changes):
    system = {
        "name": "D",
        "service": {"law": "exp", "mean": 1},
        "route": [{"to": "out"}],
    } | system_changes
    return {
        "source": [
            {"name": "S", "interval": {"law": "exp", "mean": 2}, "route": [{"to": "D"}]}
        ],
        "system": [system],
    }


def test_infinite_counts_and_defaults():
    network = network_from_dict(_minimal(channels="inf"))
    assert network.system("D").channels == float("inf")
    assert network.system("D").capacity == float("inf")
    assert network.time_unit == "од. часу"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"chanels": 2}, "невідомі параметри"),
        ({"channels": 1.5}, "ціле число"),
        ({"service": {"law": "gauss", "mean": 1}}, "D: невідомий law"),
        ({"service": {"law": "unif", "min": 1}}, "D: не задано 'max'"),
        ({"route": [{"to": "out", "blocked_if": "queue(X) > 0"}]}, "згадує"),
        ({"route": [{"to": "out", "blocked_if": " "}]}, "непорожнім"),
        (
            {"route": [{"to": "out", "priority": 1.5}, {"to": "D", "priority": 2}]},
            "цілим",
        ),
        (
            {
                "route": [
                    {"to": "out", "probability": 0.4},
                    {"to": "D", "probability": 0.4},
                ]
            },
            "в сумі 1",
        ),
    ],
)
def test_invalid_descriptions_are_reported(changes, message):
    with pytest.raises(NetworkError, match=message):
        network_from_dict(_minimal(**changes))


@pytest.mark.parametrize(
    "delay",
    [
        5,
        {"law": ["exp"], "mean": 2},
        {"law": "exp", "mean": "2"},
        {"law": "exp", "mean": True},
        {"law": "const", "value": float("nan")},
    ],
)
def test_malformed_delay_is_reported(delay):
    with pytest.raises(NetworkError):
        network_from_dict(_minimal(service=delay))


@pytest.mark.parametrize("routes", [5, [5], [{"to": ["D"]}]])
def test_malformed_routes_are_reported(routes):
    with pytest.raises(NetworkError):
        network_from_dict(_minimal(route=routes))


def test_source_must_be_array_of_tables():
    with pytest.raises(NetworkError, match="масивом таблиць"):
        network_from_dict(_minimal() | {"source": {"name": "S"}})


def test_first_arrival_and_time_unit_are_read():
    data = _minimal() | {"time_unit": "хв"}
    data["source"][0]["first_arrival"] = 0
    network = network_from_dict(data)
    assert network.time_unit == "хв"
    assert network.sources[0].first_arrival == 0
