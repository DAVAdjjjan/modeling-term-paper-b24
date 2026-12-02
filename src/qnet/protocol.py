"""Протокол подій: що сталося в кожен момент і який стан після цього."""

from __future__ import annotations

from collections.abc import Callable

from petri import Phase, TraceEvent
from qnet.elements import ADMISSION, BRANCHING_PREFIX, REFUSAL, ROUTE_PREFIX
from qnet.network import EXIT, Network
from qnet.simulation import Simulation

Snapshot = Callable[[Simulation], dict]


def event_text(event: TraceEvent) -> str | None:
    """Перехід без затримки видно на запуску, із затримкою — на виході."""
    owner, name = event.owner, event.transition
    is_route = name.startswith(ROUTE_PREFIX)
    is_immediate = is_route or name in (ADMISSION, REFUSAL)
    shown_phase = Phase.START if is_immediate else Phase.FINISH
    if event.phase is not shown_phase:
        return None
    if is_route:
        return _route_text(owner, name.removeprefix(ROUTE_PREFIX))
    if is_immediate:
        return f"{owner}: {name.lower()}"
    return f"{owner}.{name} (вихід)"


def _route_text(owner: str, target: str) -> str:
    target = "Вихід" if target == EXIT else target
    return f"{owner.removeprefix(BRANCHING_PREFIX)} → {target}"


def step_protocol(
    network: Network,
    until: float,
    snapshot: Snapshot,
    *,
    seed: int,
    start: float = 0.0,
) -> list[dict]:
    """Події кожного моменту та стан після них."""
    rows: list[dict] = []
    pending: list[str] = []

    def on_event(event: TraceEvent) -> None:
        if event.time >= start and (text := event_text(event)):
            pending.append(text)

    def on_step(sim: Simulation, time: float) -> None:
        if pending:
            rows.append({"time": time, "events": list(pending), **snapshot(sim)})
            pending.clear()

    Simulation(network, seed=seed, trace=on_event, observer=on_step).advance(until)
    return rows
