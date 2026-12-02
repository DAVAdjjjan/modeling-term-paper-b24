"""Протоколи подій детермінованих прикладів."""

from __future__ import annotations

from qnet import Simulation, load_network
from qnet.protocol import step_protocol
from study.common import MODELS, Seeds

TRACE_PLACES = ("D1.Вхід", "D1.Пристрої", "D1.Оброблено", "D2.Пристрої", "Вихід")
TRACE_ELEMENTS = ("S", "D1", "D2")


def blocking_protocol() -> list[dict]:
    """Блокування пристрою: маркірування позицій і моменти наступних виходів."""

    def snapshot(sim: Simulation) -> dict:
        marking = sim.marking()
        return {
            "marking": {name: marking[name] for name in TRACE_PLACES},
            "exits": {name: sim.next_exit(name) for name in TRACE_ELEMENTS},
        }

    network = load_network(MODELS / "trace_blocking.toml")
    return step_protocol(network, 6.0, snapshot, seed=Seeds.VERIFICATION)


def time_condition_protocol() -> list[dict]:
    """Блокування надходження на інтервалі часу."""

    def snapshot(sim: Simulation) -> dict:
        source = sim.result().sources["S"]
        return {
            "next_arrival": sim.next_exit("S"),
            "generated": source.generated,
            "blocked_attempts": source.blocked_attempts,
            "exited": sim.marking()["Вихід"],
        }

    network = load_network(MODELS / "trace_time.toml")
    return step_protocol(network, 7.0, snapshot, seed=Seeds.VERIFICATION)


PROTOCOLS = {
    "Блокування пристрою": blocking_protocol,
    "Блокування надходження на інтервалі часу": time_condition_protocol,
}


def main() -> None:
    for title, protocol in PROTOCOLS.items():
        print(title)
        for row in protocol():
            time, events = row.pop("time"), row.pop("events")
            print(f"  t = {time:g}: {'; '.join(events)} | {row}")


if __name__ == "__main__":
    main()
