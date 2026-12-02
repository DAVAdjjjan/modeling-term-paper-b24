"""Умова блокування маршруту B(S, t), наприклад ``queue(D1) < capacity(D1)``.

Вираз перетворюється на дерево функцій, тож виконати довільний код неможливо.
"""

from __future__ import annotations

import ast
import operator
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Protocol


class NetworkState(Protocol):
    """Величини стану СМО, доступні в умові блокування."""

    def queue(self, system: str) -> int: ...
    def capacity(self, system: str) -> float: ...
    def busy(self, system: str) -> int: ...
    def blocked(self, system: str) -> int: ...
    def free(self, system: str) -> float: ...
    def inside(self, system: str) -> int: ...


STATE_FUNCTIONS = frozenset({"queue", "capacity", "busy", "blocked", "free", "inside"})

Evaluator = Callable[[NetworkState, float], float | bool]

_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}
_UNARY = {
    ast.Not: operator.not_,
    ast.USub: operator.neg,
}
_COMPARE = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
}


class ConditionError(ValueError):
    """Вираз умови блокування записано неправильно."""


@dataclass(frozen=True)
class Condition:
    """``time_points`` — числа, з якими умова порівнює момент часу t.

    Умови рівні, якщо збігаються їхні тексти.
    """

    text: str
    systems: frozenset[str] = field(compare=False)
    time_points: tuple[float, ...] = field(compare=False)
    evaluator: Evaluator = field(compare=False, repr=False)

    def holds(self, state: NetworkState, time: float) -> bool:
        try:
            return bool(self.evaluator(state, time))
        except ZeroDivisionError as error:
            raise ConditionError(f"ділення на нуль в умові {self.text!r}") from error

    def __reduce__(self) -> tuple[Callable[[str], Condition], tuple[str]]:
        """Дерево функцій не серіалізується, тож між процесами передається текст."""
        return parse_condition, (self.text,)

    def __str__(self) -> str:
        return self.text


def parse_condition(text: str) -> Condition:
    text = text.strip()
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as error:
        raise ConditionError(f"синтаксична помилка в умові {text!r}") from error
    compiler = _Compiler(text)
    evaluator = compiler.compile(tree.body)
    return Condition(
        text=text,
        systems=frozenset(compiler.systems),
        time_points=tuple(sorted(compiler.time_points)),
        evaluator=evaluator,
    )


class _Compiler:
    """Перетворює вираз на функцію, збираючи згадані СМО й моменти часу."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.systems: set[str] = set()
        self.time_points: set[float] = set()

    def compile(self, node: ast.expr) -> Evaluator:
        match node:
            case ast.Constant(value=bool() | int() | float() as value):
                return lambda _state, _time: value
            case ast.Call():
                return self._call(node)
            case ast.Compare():
                return self._comparison(node)
            case ast.BoolOp():
                return self._boolean(node)
            case ast.UnaryOp():
                return self._unary(node)
            case ast.BinOp():
                return self._binary(node)
            case ast.Name(id="t"):
                raise self._error("момент часу t можна лише порівнювати з числом")
        raise self._forbidden(node)

    def _call(self, node: ast.Call) -> Evaluator:
        if not isinstance(node.func, ast.Name) or node.func.id not in STATE_FUNCTIONS:
            raise self._error(f"невідома функція {ast.unparse(node.func)!r}")
        function = node.func.id
        if len(node.args) != 1 or node.keywords:
            raise self._error(f"функція {function} приймає одну назву СМО")
        system = self._system_name(node.args[0], function)
        self.systems.add(system)
        read = operator.methodcaller(function, system)
        return lambda state, _time: read(state)  # наприклад, state.queue("D1")

    def _system_name(self, node: ast.expr, function: str) -> str:
        match node:
            case ast.Name(id=name) | ast.Constant(value=str() as name):
                return name
        raise self._error(f"аргументом {function} має бути назва СМО")

    def _boolean(self, node: ast.BoolOp) -> Evaluator:
        parts = [self.compile(value) for value in node.values]
        combine = all if isinstance(node.op, ast.And) else any
        return lambda state, time: combine(part(state, time) for part in parts)

    def _unary(self, node: ast.UnaryOp) -> Evaluator:
        apply = _UNARY.get(type(node.op))
        if apply is None:
            raise self._forbidden(node)
        operand = self.compile(node.operand)
        return lambda state, time: apply(operand(state, time))

    def _binary(self, node: ast.BinOp) -> Evaluator:
        apply = _BINARY.get(type(node.op))
        if apply is None:
            raise self._forbidden(node)
        left, right = self.compile(node.left), self.compile(node.right)
        return lambda state, time: apply(left(state, time), right(state, time))

    def _comparison(self, node: ast.Compare) -> Evaluator:
        """Ланцюжок ``a < b <= c`` — кон'юнкція порівнянь сусідніх операндів."""
        nodes = [node.left, *node.comparators]
        self._register_time_points(nodes)
        operands = [self._operand(operand) for operand in nodes]
        operators = [self._comparison_operator(op) for op in node.ops]

        def evaluate(state: NetworkState, time: float) -> bool:
            values = [operand(state, time) for operand in operands]
            neighbours = zip(operators, values[:-1], values[1:], strict=True)
            return all(compare(left, right) for compare, left, right in neighbours)

        return evaluate

    def _comparison_operator(self, op: ast.cmpop) -> Callable[[float, float], bool]:
        if type(op) not in _COMPARE:
            raise self._error(f"недозволене порівняння {type(op).__name__}")
        return _COMPARE[type(op)]

    def _operand(self, node: ast.expr) -> Evaluator:
        if _is_time(node):
            return lambda _state, time: time
        return self.compile(node)

    def _register_time_points(self, nodes: list[ast.expr]) -> None:
        """Момент часу t допускається лише поруч із числами."""
        for left, right in pairwise(nodes):
            if _is_time(left):
                self.time_points.add(self._time_point(right))
            if _is_time(right):
                self.time_points.add(self._time_point(left))

    def _time_point(self, node: ast.expr) -> float:
        value = _number(node)
        if value is None:
            raise self._error("момент часу t можна лише порівнювати з числом")
        return value

    def _forbidden(self, node: ast.expr) -> ConditionError:
        return self._error(f"недозволений елемент {ast.unparse(node)!r}")

    def _error(self, message: str) -> ConditionError:
        return ConditionError(f"{message} в умові {self.text!r}")


def _is_time(node: ast.expr) -> bool:
    return isinstance(node, ast.Name) and node.id == "t"


def _number(node: ast.expr) -> float | None:
    """Число, можливо від'ємне; True і False числами не вважаються."""
    match node:
        case ast.UnaryOp(op=ast.USub(), operand=operand):
            value = _number(operand)
            return None if value is None else -value
        case ast.Constant(value=bool()):
            return None
        case ast.Constant(value=int() | float() as value):
            return float(value)
    return None
