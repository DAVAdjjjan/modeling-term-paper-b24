"""Короткі конструктори елементів мережі для тестів (сталі затримки)."""

import math

from qnet import EXIT, Constant, Route, ServiceSystem, Source, parse_condition


def route(target: str = EXIT, **kwargs) -> Route:
    text = kwargs.pop("blocked_if", None)
    condition = parse_condition(text) if text else None
    return Route(target, blocked_if=condition, **kwargs)


def source(
    name: str, interval: float, *routes: Route, first: float | None = 0.0
) -> Source:
    return Source(name, Constant(interval), routes, first)


def system(
    name: str,
    service: float,
    *routes: Route,
    channels: float = 1,
    capacity: float = math.inf,
) -> ServiceSystem:
    return ServiceSystem(name, Constant(service), routes, channels, capacity)
