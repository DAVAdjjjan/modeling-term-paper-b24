"""Модель обробки деталей роботами вздовж стрічки конвеєра (рисунок 3.1 посібника)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from qnet import (
    EXIT,
    Constant,
    Exponential,
    Network,
    Route,
    ServiceSystem,
    Source,
    parse_condition,
)

SOURCE = "S"


class Policy(StrEnum):
    """Правило руху деталі, яка проїхала повз усіх роботів і не знайшла місця."""

    CIRCULATE = "circulate"
    WAIT_AT_LAST = "wait-at-last"
    WAIT_AT_FIRST = "wait-at-first"


@dataclass(frozen=True)
class ConveyorParameters:
    """Час — у хвилинах; ``arrival_mean`` = 1/λ, ``service_mean`` = 1/μ,
    ``places`` — місця очікування перед кожним роботом."""

    robots: int = 5
    places: int = 1
    arrival_mean: float = 0.25
    service_mean: float = 1.0
    travel: float = 0.5
    return_time: float = 3.0
    policy: Policy = Policy.CIRCULATE


def robot(i: int) -> str:
    return f"D{i}"


def belt(i: int) -> str:
    """Відрізок стрічки до робота i; відрізок 1 повертає деталь на початок."""
    return f"C{i}"


def build_conveyor(params: ConveyorParameters = ConveyorParameters()) -> Network:
    if params.robots < 1:
        raise ValueError("потрібен хоча б один робот")
    numbers = range(1, params.robots + 1)
    source = Source(
        SOURCE, Exponential(params.arrival_mean), _routes_at_robot(1, params)
    )
    robots = [_robot_system(i, params) for i in numbers]
    belts = [_belt_system(i, params) for i in numbers]
    return Network(
        name="Обробка деталей роботами вздовж конвеєра",
        sources=(source,),
        systems=(*robots, *belts),
        time_unit="хв",
    )


def _robot_system(i: int, params: ConveyorParameters) -> ServiceSystem:
    return ServiceSystem(
        robot(i),
        Exponential(params.service_mean),
        routes=(Route(EXIT),),
        capacity=params.places,
    )


def _belt_system(i: int, params: ConveyorParameters) -> ServiceSystem:
    returns = i == 1
    travel = params.return_time if returns else params.travel
    return ServiceSystem(
        belt(i),
        Constant(travel),
        routes=_routes_at_robot(i, params, returned=returns),
        channels=math.inf,
    )


def _routes_at_robot(
    i: int, params: ConveyorParameters, *, returned: bool = False
) -> tuple[Route, ...]:
    """Деталь їде далі, лише якщо робот не може її прийняти."""
    accepts = _acceptance_condition(i)
    if _waits(i, params, returned):
        return (Route(robot(i), blocked_if=parse_condition(f"not ({accepts})")),)
    onward = belt(1) if i == params.robots else belt(i + 1)
    return (
        Route(onward, priority=2, blocked_if=parse_condition(accepts)),
        Route(robot(i), priority=1),
    )


def _waits(i: int, params: ConveyorParameters, returned: bool) -> bool:
    """Чи чекає деталь біля робота i, доки він не зможе її прийняти."""
    match params.policy:
        case Policy.WAIT_AT_LAST:
            return i == params.robots
        case Policy.WAIT_AT_FIRST:
            return i == 1 and returned
    return False


def _acceptance_condition(i: int) -> str:
    """Умова посібника Qi < max для max = 0 ніколи не виконується, тому враховано
    й вільного робота; для max ≥ 1 обидві умови збігаються."""
    name = robot(i)
    return f"free({name}) > 0 or queue({name}) < capacity({name})"
