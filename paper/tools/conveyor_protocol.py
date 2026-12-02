"""Показовий фрагмент протоколу подій моделі ділянки для додатка записки."""

from __future__ import annotations

from operator import itemgetter

from qnet import Simulation
from qnet.protocol import step_protocol
from study.common import Seeds
from study.conveyor import SOURCE, ConveyorParameters, belt, build_conveyor, robot

WINDOW = 1.0
"""Тривалість фрагмента, хв."""
SEARCH_START, SEARCH_END = 100.0, 2_000.0
MAX_ROWS = 14


def conveyor_protocol() -> list[dict]:
    """Хвилина, у якій деталі потрапляють до найбільшої кількості різних роботів.

    Крім того, деталь іде до першого робота й повз нього та повертається з кінця
    стрічки на початок.
    """
    params = ConveyorParameters()
    robots = [robot(i) for i in range(1, params.robots + 1)]

    def snapshot(sim: Simulation) -> dict:
        return {
            "robots": {
                name: {
                    "K": 2 if sim.blocked(name) else sim.busy(name),
                    "L": sim.queue(name),
                }
                for name in robots
            },
            "inside": sim.requests_inside,
        }

    rows = step_protocol(
        build_conveyor(params),
        SEARCH_END,
        snapshot,
        seed=Seeds.VERIFICATION,
        start=SEARCH_START,
    )
    required = {
        f"{SOURCE} → {robot(1)}",
        f"{SOURCE} → {belt(2)}",
        f"{belt(params.robots)} → {belt(1)}",
    }
    to_robot = {f"{belt(i)} → {robot(i)}" for i in range(2, params.robots + 1)}
    fragments = []
    start = SEARCH_START
    while start + WINDOW <= SEARCH_END:
        fragment = [r for r in rows if start <= r["time"] < start + WINDOW]
        events = {event for r in fragment for event in r["events"]}
        if required <= events and len(fragment) <= MAX_ROWS:
            fragments.append((len(to_robot & events), fragment))
        start += WINDOW
    return max(fragments, key=itemgetter(0))[1]
