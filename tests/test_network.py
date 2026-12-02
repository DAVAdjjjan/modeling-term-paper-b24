import math

import pytest

from builders import route, source, system
from qnet import Network, Route
from qnet.network import NetworkError


@pytest.mark.parametrize(
    "routes",
    [
        [],
        [Route("A", probability=0.5), Route("B", priority=1)],
        [Route("A", probability=0.5), Route("B", probability=0.4)],
        [Route("A", priority=1), Route("B", priority=1)],
        [Route("A"), Route("B")],
    ],
)
def test_inconsistent_routes_are_rejected(routes):
    with pytest.raises(NetworkError):
        system("D", 1, *routes)


def test_network_rejects_unknown_targets_conditions_and_duplicates():
    with pytest.raises(NetworkError, match="невідомої СМО"):
        Network("n", (source("S", 1, route("Z")),), ())
    with pytest.raises(NetworkError, match="згадує"):
        Network(
            "n",
            (source("S", 1, route("A", blocked_if="queue(B) > 0")),),
            (system("A", 1, route()),),
        )
    with pytest.raises(NetworkError, match="повторюються"):
        Network("n", (source("A", 1, route("A")),), (system("A", 1, route()),))


def test_elements_validate_their_parameters():
    with pytest.raises(NetworkError):
        system("A", 1, route(), channels=0)
    with pytest.raises(NetworkError):
        system("A", 1, route(), capacity=1.5)
    with pytest.raises(NetworkError):
        source("S", 1, route(), first=-1.0)
    with pytest.raises(NetworkError, match="черги немає"):
        system("A", 1, route(), channels=math.inf, capacity=2)
    assert math.isinf(system("A", 1, route(), channels=math.inf).channels)


def test_source_needs_positive_interval():
    with pytest.raises(NetworkError, match="інтервал"):
        source("S", 0, route("D"))


def test_single_route_probability_must_be_one():
    with pytest.raises(NetworkError, match="в сумі 1"):
        system("D", 1, route(probability=0.3))
    system("D", 1, route(probability=1.0))
