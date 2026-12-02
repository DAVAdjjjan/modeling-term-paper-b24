"""Інваріанти Петрі-об'єктної моделі мережі масового обслуговування."""

import math

import pytest

from builders import route, source, system
from qnet import Network, Simulation, load_network
from study.common import MODELS
from study.conveyor import ConveyorParameters, Policy, build_conveyor

NETWORKS = {
    "конвеєр": build_conveyor(ConveyorParameters(places=2)),
    "очікування біля останнього": build_conveyor(
        ConveyorParameters(policy=Policy.WAIT_AT_LAST)
    ),
    **{
        name: load_network(MODELS / f"{name}.toml")
        for name in ("verify_overflow", "verify_blocking", "verify_jackson")
    },
}


@pytest.mark.parametrize("name", NETWORKS)
def test_resources_and_requests_are_conserved_after_every_step(name):
    """Пристрої та місця нікуди не зникають, а запити рахуються без втрат."""
    network = NETWORKS[name]
    checked = 0

    def check(sim: Simulation, _time: float) -> None:
        nonlocal checked
        checked += 1
        for spec in network.systems:
            obj = sim._parts.systems[spec.name]
            held = int(obj.timed_transition.busy_channels.value) + obj.output.tokens
            if math.isfinite(spec.channels):
                assert obj.devices.tokens + held == spec.channels
            if obj.limit is not None:
                assert (
                    obj.limit.free_slots.tokens + obj.queue.tokens + held
                    == spec.capacity + spec.channels
                )
            assert all(place.tokens >= 0 for place in obj.petri_object.places)
        for obj in sim._parts.sources.values():
            held = int(obj.timed_transition.busy_channels.value) + obj.output.tokens
            assert obj.generator.tokens + held == 1
        result = sim.result()
        generated = sum(s.generated for s in result.sources.values())
        assert sim.requests_inside == generated - result.exited - result.refused

    Simulation(network, seed=7, observer=check).advance(120)
    assert checked > 100


def test_warmup_reset_counts_only_the_observation_window():
    """Лічильники й середні починаються з моменту скидання, стан зберігається."""
    network = load_network(MODELS / "verify_mmck.toml")
    result = Simulation(network, seed=3).run(until=1_000, warmup=800)
    whole = Simulation(network, seed=3).run(until=1_000)
    assert result.duration == pytest.approx(200)
    assert 0 < result.systems["D"].arrivals < whole.systems["D"].arrivals
    assert result.systems["D"].max_queue <= whole.systems["D"].max_queue


def test_blocked_request_holds_its_place():
    """Поки запит заблоковано в D1, місце в D1 не звільняється, і наступні запити
    отримують відмову."""
    network = Network(
        "блокування займає місце",
        (source("S", 1, route("D1")),),
        (
            system("D1", 0.5, route("D2", blocked_if="free(D2) == 0"), capacity=0),
            system("D2", 100, route(), capacity=0),
        ),
    )
    result = Simulation(network).run(until=10)
    d1 = result.systems["D1"]
    assert d1.blocked_attempts == 1
    assert d1.refusals == d1.arrivals - 2


def test_zero_service_time_does_not_leave_traces_in_statistics():
    """Запит, який одразу проходить СМО, не займає ні черги, ні пристрою."""
    network = Network(
        "миттєва обробка",
        (source("S", 1, route("D")),),
        (system("D", 0, route()),),
    )
    result = Simulation(network).run(until=10)
    d = result.systems["D"]
    assert (d.arrivals, d.processed) == (11, 11)
    assert (d.max_queue, d.mean_queue, d.mean_busy) == (0, 0, 0)
