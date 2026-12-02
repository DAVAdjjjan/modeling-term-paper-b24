"""Завантаження опису мережі масового обслуговування з файлу TOML."""

from __future__ import annotations

import math
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from petri.distributions import Constant, Delay, Erlang, Exponential, Normal, Uniform
from qnet.conditions import Condition, parse_condition
from qnet.network import DEFAULT_TIME_UNIT, Network, Route, ServiceSystem, Source
from qnet.toml_table import Table

LAWS: dict[str, tuple[Callable[..., Delay], dict[str, str]]] = {
    "exp": (Exponential, {"mean": "mean"}),
    "unif": (Uniform, {"min": "low", "max": "high"}),
    "norm": (Normal, {"mean": "mean", "sd": "sd"}),
    "erlang": (Erlang, {"mean": "mean", "k": "k"}),
    "const": (Constant, {"value": "value"}),
}
"""Закон розподілу → клас і відповідність параметрів у файлі полям класу."""


def load_network(path: str | Path) -> Network:
    with Path(path).open("rb") as file:
        return network_from_dict(tomllib.load(file))


def network_from_dict(data: Mapping[str, Any]) -> Network:
    table = Table(data, "мережа")
    table.allow_only("name", "time_unit", "source", "system")
    return Network(
        name=table.optional_text("name") or "Мережа масового обслуговування",
        sources=tuple(_source(t) for t in table.tables("source")),
        systems=tuple(_system(t) for t in table.tables("system")),
        time_unit=table.optional_text("time_unit") or DEFAULT_TIME_UNIT,
    )


def _source(table: Table) -> Source:
    table = table.named("надходження")
    table.allow_only("name", "interval", "first_arrival", "route")
    return Source(
        name=table.owner,
        interval=_delay(table.table("interval")),
        routes=_routes(table),
        first_arrival=table.optional_number("first_arrival"),
    )


def _system(table: Table) -> ServiceSystem:
    table = table.named("СМО")
    table.allow_only("name", "channels", "capacity", "service", "route")
    return ServiceSystem(
        name=table.owner,
        service=_delay(table.table("service")),
        routes=_routes(table),
        channels=table.count("channels", default=1),
        capacity=table.count("capacity", default=math.inf),
    )


def _delay(table: Table) -> Delay:
    factory, fields = LAWS[table.choice("law", LAWS)]
    table.allow_only("law", *fields)
    parameters = {field: table.number(key) for key, field in fields.items()}
    try:
        return factory(**parameters)
    except ValueError as error:
        raise table.error(str(error)) from error


def _routes(table: Table) -> tuple[Route, ...]:
    table.require("route")
    return tuple(_route(route) for route in table.tables("route"))


def _route(table: Table) -> Route:
    table.allow_only("to", "probability", "priority", "blocked_if")
    return Route(
        target=table.text("to"),
        probability=table.optional_number("probability"),
        priority=table.optional_integer("priority"),
        blocked_if=_condition(table.optional_text("blocked_if")),
    )


def _condition(text: str | None) -> Condition | None:
    return parse_condition(text) if text else None
