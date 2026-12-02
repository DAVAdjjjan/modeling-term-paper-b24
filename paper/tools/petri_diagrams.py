"""Рисунки Петрі-об'єктів у позначеннях таблиць 3.2 і 3.3 посібника.

Позиція — коло з кількістю маркерів, перехід — вузький прямокутник із назвою
над ним та затримкою й парою «пріоритет, ймовірність» під ним. Позиції, призначені
для ототожнення з іншими Петрі-об'єктами, зафарбовані сірим.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from itertools import pairwise

from matplotlib.patches import Circle, FancyArrowPatch, Rectangle, Wedge

from tools.canvas import (
    LINE,
    SMALL_FONT,
    Point,
    arrow,
    canvas,
    line,
    rounded_box,
    text,
)
from tools.style import save

INTERFACE = "0.85"
LABEL_GAP = 0.12
ROW = 0.48


def indexed(name: str, index: str) -> str:
    return rf"{name}$_\mathregular{{{index}}}$"


class PlaceShape:
    def __init__(
        self,
        ax,
        at: Point,
        name: str,
        tokens: str = "",
        *,
        interface: bool = False,
        label: str = "above",
    ) -> None:
        self.center = at
        self.radius = 0.42 if len(tokens) <= 2 else 0.62
        ax.add_patch(
            Circle(
                at,
                self.radius,
                facecolor=INTERFACE if interface else "white",
                edgecolor="black",
                lw=LINE,
                zorder=3,
            )
        )
        text(ax, at, tokens, size=SMALL_FONT, zorder=4)
        x, y = at
        reach = self.radius + LABEL_GAP
        position, alignment = {
            "above": ((x, y + reach), {"va": "bottom"}),
            "left": ((x - reach, y), {"ha": "right"}),
            "right": ((x + reach, y), {"ha": "left"}),
        }[label]
        text(ax, position, name, **alignment)

    def edge(self, toward: Point) -> Point:
        (x, y), (tx, ty) = self.center, toward
        length = math.hypot(tx - x, ty - y)
        return (
            x + self.radius * (tx - x) / length,
            y + self.radius * (ty - y) / length,
        )


class TransitionShape:
    width, height = 0.24, 0.96

    def __init__(self, ax, at: Point, name: str, *below: str, guard: str = "") -> None:
        self.center = at
        rounded_box(ax, at, self.width, self.height, rounding=0.06)
        x, y = at
        top = y + self.height / 2 + LABEL_GAP
        bottom = y - self.height / 2 - LABEL_GAP
        text(ax, (x, top), name, va="bottom")
        text(ax, (x, top + 0.5), guard, va="bottom")
        text(ax, (x, bottom), "\n".join(below), size=SMALL_FONT, va="top")

    def side(self, toward: Point, shift: float = 0.0) -> Point:
        """Точка на лівій або правій стороні, зсунута по висоті на ``shift``."""
        x, y = self.center
        return x + math.copysign(self.width / 2, toward[0] - x), y + shift


def arc_in(
    ax, place: PlaceShape, transition: TransitionShape, shift: float = 0.0
) -> None:
    end = transition.side(place.center, shift)
    arrow(ax, place.edge(end), end)


def arc_out(
    ax, transition: TransitionShape, place: PlaceShape, shift: float = 0.0
) -> None:
    start = transition.side(place.center, shift)
    arrow(ax, start, place.edge(start))


# ---- Петрі-об'єкти -------------------------------------------------------------


def source_object() -> None:
    fig, ax = canvas(8.6, 2.6)
    generator = PlaceShape(ax, (1.1, 1.3), "Генератор", "1", interface=True)
    arrival = TransitionShape(ax, (4.2, 1.3), "Надходження", "d")
    output = PlaceShape(ax, (7.3, 1.3), "Згенеровано", interface=True)
    arc_in(ax, generator, arrival)
    arc_out(ax, arrival, output)
    save(fig, "petri_source")


def system_object() -> None:
    fig, ax = canvas(16.2, 7.0)
    row, resources, lower = 3.7, 5.7, 1.0
    text(ax, (0.0, 6.7), "а)", ha="left")
    entry = PlaceShape(ax, (1.6, row), "Вхід", interface=True)
    admission = TransitionShape(ax, (4.6, row), "Прийом", "0", "1, 1")
    queue = PlaceShape(ax, (7.4, row), "Черга")
    service = TransitionShape(ax, (10.7, row), "Обробка", "d")
    processed = PlaceShape(ax, (13.9, row), "Оброблено", interface=True)
    slots = PlaceShape(ax, (1.6, resources), "Місця", "max+c", interface=True)
    devices = PlaceShape(ax, (7.4, resources), "Пристрої", "c", interface=True)
    refusal = TransitionShape(ax, (4.6, lower), "Відмова", "0", "0, 1")
    refused = PlaceShape(ax, (7.4, lower), "Відмови")
    arc_in(ax, entry, admission)
    arc_in(ax, slots, admission, 0.3)
    arc_out(ax, admission, queue)
    arc_in(ax, queue, service)
    arc_in(ax, devices, service, 0.3)
    arc_out(ax, service, processed)
    arc_out(ax, refusal, refused)
    corner = (entry.center[0], lower)
    arrow(ax, entry.edge(corner), corner, refusal.side(corner))

    text(ax, (9.6, 1.9), "б)", ha="left")
    entry = PlaceShape(ax, (10.7, lower), "Вхід", interface=True)
    service = TransitionShape(ax, (13.0, lower), "Обробка", "d")
    processed = PlaceShape(ax, (15.2, lower), "Оброблено", interface=True)
    arc_in(ax, entry, service)
    arc_out(ax, service, processed)
    save(fig, "petri_system")


def branching_object() -> None:
    fig, ax = canvas(12.6, 6.4)
    upper, middle, lower = 4.5, 2.8, 1.1
    entry = PlaceShape(ax, (1.0, middle), "Вхід", interface=True)
    slots = PlaceShape(ax, (7.4, middle), "Місця  ", interface=True, label="left")
    devices = PlaceShape(ax, (10.0, middle), "Пристрої", interface=True, label="right")
    for k, y, sign in (("1", upper, -1), ("2", lower, 1)):
        transition = TransitionShape(
            ax,
            (4.0, y),
            f"→ {indexed('Y', k)}",
            "0",
            f"{indexed('r', k)}, {indexed('b', k)}",
            guard=f"{indexed('B', k)}(S, t) = 0",
        )
        output = PlaceShape(ax, (10.0, y), f"Вихід {k}", interface=True, label="right")
        arc_in(ax, entry, transition)
        arc_out(ax, transition, output, -0.2 * sign)
        arc_out(ax, transition, devices)
        arc_out(ax, transition, slots, 0.2 * sign)
    save(fig, "petri_branching")


# ---- Піктограми таблиці позначень ------------------------------------------------


def icons() -> None:
    _, ax = canvas(2.8, 1.0)
    PlaceShape(ax, (1.4, 0.5), "", "M")
    save(ax.figure, "icon_place")

    _, ax = canvas(2.8, 2.2)
    TransitionShape(ax, (1.4, 1.2), "назва", "d", "r, b")
    save(ax.figure, "icon_transition")

    _, ax = canvas(2.8, 2.4)
    for y, reverse in ((1.8, False), (0.6, True)):
        place = PlaceShape(ax, (0.6, y), "")
        transition = TransitionShape(ax, (2.3, y), "")
        (arc_out if reverse else arc_in)(
            ax, *((transition, place) if reverse else (place, transition))
        )
        text(ax, (1.6, y + 0.28), "k", size=SMALL_FONT)
        line(ax, (1.48, y - 0.14), (1.62, y + 0.14))
    save(ax.figure, "icon_arcs")

    _, ax = canvas(2.8, 1.7)
    TransitionShape(ax, (1.4, 0.55), "B(S, t) = 0")
    save(ax.figure, "icon_guard")

    _, ax = canvas(3.0, 2.8)
    ObjectBox(
        ax, 0.15, 2.75, "Назва", source_miniature, ("позиція", "L"), ("позиція", "R")
    )
    save(ax.figure, "icon_object")

    _, ax = canvas(2.8, 1.0)
    half_circle(ax, (0.95, 0.4), "R")
    half_circle(ax, (1.85, 0.4), "L")
    line(ax, (0.95, 0.4), (1.85, 0.4))
    for x in (0.5, 2.3):
        text(ax, (x, 0.75), "позиція", size=SMALL_FONT)
    save(ax.figure, "icon_identification")

    _, ax = canvas(2.8, 0.9)
    line(ax, (0.6, 0.45), (2.2, 0.45))
    for x in (0.55, 2.25):
        named_box(ax, (x, 0.45), "ім’я", width=0.9, height=0.65)
    save(ax.figure, "icon_link")

    _, ax = canvas(2.8, 1.6)
    group(ax, (1.3, 0.5), "назва", "1…n")
    save(ax.figure, "icon_group")


# ---- Петрі-об'єктна модель ------------------------------------------------------


class Miniature:
    """Зменшене зображення мережі Петрі всередині прямокутника Петрі-об'єкта."""

    radius, width, height = 0.08, 0.06, 0.2
    step, row = 0.4, 0.27

    def __init__(self, ax, center: Point) -> None:
        self.ax = ax
        self.x, self.y = center

    def at(self, dx: float, dy: float) -> Point:
        return self.x + dx * self.step, self.y + dy * self.row

    def place(self, dx: float, dy: float = 0.0, *, interface: bool = True) -> None:
        color = INTERFACE if interface else "white"
        self.ax.add_patch(
            Circle(self.at(dx, dy), self.radius, fc=color, ec="black", lw=0.6, zorder=3)
        )

    def transition(self, dx: float, dy: float = 0.0) -> None:
        x, y = self.at(dx, dy)
        corner = (x - self.width / 2, y - self.height / 2)
        self.ax.add_patch(
            Rectangle(
                corner,
                self.width,
                self.height,
                fc="white",
                ec="black",
                lw=0.6,
                zorder=3,
            )
        )

    def arc(self, start: Point, end: Point) -> None:
        (x1, y1), (x2, y2) = self.at(*start), self.at(*end)
        length = math.hypot(x2 - x1, y2 - y1)
        gap = self.radius / length
        self.ax.add_patch(
            FancyArrowPatch(
                (x1 + gap * (x2 - x1), y1 + gap * (y2 - y1)),
                (x2 - gap * (x2 - x1), y2 - gap * (y2 - y1)),
                arrowstyle="-|>",
                mutation_scale=3.5,
                lw=0.5,
                color="black",
                shrinkA=0,
                shrinkB=0,
                zorder=2.5,
            )
        )

    def chain(self, *points: Point) -> None:
        for start, end in pairwise(points):
            self.arc(start, end)


def source_miniature(ax, center: Point) -> None:
    net = Miniature(ax, center)
    net.chain((-1, 0), (0, 0), (1, 0))
    net.place(-1)
    net.transition(0)
    net.place(1)


def belt_miniature(ax, center: Point) -> None:
    source_miniature(ax, center)


def robot_miniature(ax, center: Point) -> None:
    net = Miniature(ax, center)
    entry, admission, queue, service, processed = ((dx, 0) for dx in range(-2, 3))
    net.chain(entry, admission, queue, service, processed)
    net.arc((-2, 1), admission)
    net.arc((0, 1), service)
    net.chain(entry, (-1, -1.1), (0, -1.1))
    for dx, dy, interface in (
        (-2, 0, True),
        (-2, 1, True),
        (0, 0, False),
        (0, 1, True),
        (0, -1.1, False),
        (2, 0, True),
    ):
        net.place(dx, dy, interface=interface)
    for dx, dy in (admission, service, (-1, -1.1)):
        net.transition(dx, dy)


def source_branching_miniature(ax, center: Point) -> None:
    net = branching_routes(ax, center, (1, -1))
    for dy in (1, -1):
        net.arc((0, dy), (1.2, 0))
    net.place(1.2, 0)


def belt_branching_miniature(ax, center: Point) -> None:
    branching_routes(ax, center, (1, -1))


def robot_branching_miniature(ax, center: Point) -> None:
    net = branching_routes(ax, center, (0,))
    for dy in (1, -1):
        net.arc((0, 0), (1.2, dy))
        net.place(1.2, dy)


def branching_routes(ax, center: Point, rows: Sequence[int]) -> Miniature:
    """Вхідна позиція розгалуження і по переходу з вихідною позицією на маршрут."""
    net = Miniature(ax, center)
    for dy in rows:
        net.chain((-1.2, 0), (0, dy), (1.2, dy))
        net.transition(0, dy)
        net.place(1.2, dy)
    net.place(-1.2)
    return net


def exit_miniature(ax, center: Point) -> None:
    Miniature(ax, center).place(0)


def half_circle(ax, at: Point, side: str) -> None:
    """Позиція для ототожнення: півколо назовні від рамки Петрі-об'єкта."""
    start = 90 if side == "L" else -90
    ax.add_patch(Wedge(at, 0.11, start, start + 180, color="black", zorder=4))


class ObjectBox:
    """Петрі-об'єкт: мініатюра мережі, назва й позиції для ототожнення.

    ``places`` — пари (назва позиції, бік рамки "L" або "R", на якому її ототожнюють);
    порожній бік — позицію в цьому фрагменті не ототожнюють.
    """

    width = 2.7
    header = 1.7

    def __init__(
        self,
        ax,
        left: float,
        top: float,
        name: str,
        miniature: Callable,
        *places: tuple[str, str],
    ) -> None:
        height = self.header + ROW * len(places) + 0.05
        x = left + self.width / 2
        rounded_box(ax, (x, top - height / 2), self.width, height)
        miniature(ax, (x, top - 0.5))
        text(ax, (x, top - 1.22), name, weight="bold")
        self.anchors: dict[str, Point] = {}
        for k, (label, side) in enumerate(places):
            y = top - self.header - ROW * (k + 0.1)
            if not side:
                text(ax, (x, y), label)
                continue
            sign = -1 if side == "L" else 1
            anchor = (x + sign * self.width / 2, y)
            half_circle(ax, anchor, side)
            align = "left" if side == "L" else "right"
            text(ax, (anchor[0] - sign * 0.14, y), label, ha=align)
            self.anchors[label] = anchor


def identify(ax, *pairs: tuple[ObjectBox, str, ObjectBox, str]) -> None:
    for first, first_place, second, second_place in pairs:
        line(ax, first.anchors[first_place], second.anchors[second_place])


def identify_below(
    ax, first: ObjectBox, first_place: str, second: ObjectBox, second_place: str
) -> None:
    """Ототожнення з об'єктом нижнього ряду: лінія йде вниз між стовпчиками."""
    start, end = first.anchors[first_place], second.anchors[second_place]
    turn = start[0] + 0.38
    line(ax, start, (turn, start[1]), (turn, end[1]), end)


def identification() -> None:
    """Ототожнення позицій між Петрі-об'єктами фрагмента моделі ділянки."""
    fig, ax = canvas(16.8, 8.0)
    columns = [0.1 + 3.45 * k for k in range(5)]
    top, bottom = 7.9, 3.8
    source = ObjectBox(
        ax,
        columns[0],
        top - ROW,
        "S",
        source_miniature,
        ("Генератор", "R"),
        ("Згенеровано", "R"),
    )
    source_split = ObjectBox(
        ax,
        columns[1],
        top,
        "Р(S)",
        source_branching_miniature,
        ("Вихід 1", "R"),
        ("Генератор", "L"),
        ("Вхід", "L"),
        ("Вихід 2", "R"),
    )
    belt = ObjectBox(
        ax,
        columns[2],
        top,
        indexed("C", "2"),
        belt_miniature,
        ("Вхід", "L"),
        ("Оброблено", "R"),
    )
    split = ObjectBox(
        ax,
        columns[3],
        top,
        f"Р({indexed('C', '2')})",
        belt_branching_miniature,
        ("Вихід 1", "R"),
        ("Вхід", "L"),
        ("Вихід 2", "R"),
    )
    onward = ObjectBox(
        ax,
        columns[4],
        top,
        indexed("C", "3"),
        belt_miniature,
        ("Вхід", "L"),
        ("Оброблено", ""),
    )
    first_robot = ObjectBox(
        ax,
        columns[1],
        bottom,
        indexed("D", "1"),
        robot_miniature,
        ("Вхід", "R"),
        ("Місця", ""),
        ("Пристрої", ""),
        ("Оброблено", ""),
    )
    robot = ObjectBox(
        ax,
        columns[4],
        bottom,
        indexed("D", "2"),
        robot_miniature,
        ("Вхід", "L"),
        ("Місця", "L"),
        ("Пристрої", "L"),
        ("Оброблено", "L"),
    )
    release = ObjectBox(
        ax,
        columns[3],
        bottom,
        f"Р({indexed('D', '2')})",
        robot_branching_miniature,
        ("Вихід 1", "L"),
        ("Місця", "R"),
        ("Пристрої", "R"),
        ("Вхід", "R"),
    )
    leaving = ObjectBox(ax, columns[2], bottom, "Вихід", exit_miniature, ("Вихід", "R"))
    identify(
        ax,
        (source, "Генератор", source_split, "Генератор"),
        (source, "Згенеровано", source_split, "Вхід"),
        (source_split, "Вихід 1", belt, "Вхід"),
        (belt, "Оброблено", split, "Вхід"),
        (split, "Вихід 1", onward, "Вхід"),
        (release, "Місця", robot, "Місця"),
        (release, "Пристрої", robot, "Пристрої"),
        (release, "Вхід", robot, "Оброблено"),
        (leaving, "Вихід", release, "Вихід 1"),
    )
    identify_below(ax, source_split, "Вихід 2", first_robot, "Вхід")
    identify_below(ax, split, "Вихід 2", robot, "Вхід")
    save(fig, "petri_identification")


def named_box(
    ax,
    center: Point,
    name: str,
    width: float = 1.2,
    height: float = 0.75,
    color: str = "white",
) -> None:
    rounded_box(ax, center, width, height, rounding=0.12, color=color)
    text(ax, center, name)


def group(ax, center: Point, name: str, count: str) -> None:
    """Група Петрі-об'єктів: стос прямокутників із кількістю об'єктів над ним."""
    x, y = center
    for shift in (0.2, 0.1):
        rounded_box(ax, (x + shift, y + shift), 1.2, 0.75, rounding=0.12)
    named_box(ax, center, name, color="0.93")
    text(ax, (x + 0.1, y + 0.82), count, size=SMALL_FONT)


def linked_row(ax, names: Sequence[str], y: float, step: float) -> None:
    for k, name in enumerate(names):
        x = 0.9 + step * k
        if k:
            line(ax, (x - step, y), (x, y))
        named_box(ax, (x, y), name, width=1.6, height=0.8)


def trace_model() -> None:
    """Петрі-об'єктна модель прикладу для протоколу подій."""
    fig, ax = canvas(16.2, 1.2)
    linked_row(ax, ("S", "Р(S)", "D1", "Р(D1)", "D2", "Р(D2)", "Вихід"), 0.6, 2.4)
    save(fig, "petri_trace")


def conveyor_model(robots: int = 5) -> None:
    """Групи Петрі-об'єктів ділянки та зв'язки між ними для п'яти роботів."""
    step, height = 3.1, 0.75
    groups_y, belt_y, robot_y, split_y, exit_y, return_y = 7.5, 5.6, 4.2, 2.8, 1.5, 0.5
    xs = [1.3 + step * i for i in range(robots)]
    left, right = 0.25, xs[-1] + 1.05
    middle = (xs[0] + xs[-1]) / 2
    fig, ax = canvas(right + 0.25, 8.8)

    text(ax, (left, 8.5), "а)", ha="left")
    for k, name in enumerate(("S", "Р(S)")):
        named_box(ax, (xs[0] + 2.05 * k, groups_y), name)
    for k, name in enumerate(("C", "Р(C)", "D", "Р(D)"), start=2):
        group(ax, (xs[0] + 2.05 * k, groups_y), name, "1…n")
    named_box(ax, (xs[0] + 2.05 * 6, groups_y), "Вихід")

    text(ax, (left, 6.5), "б)", ha="left")
    for i, x in enumerate(xs, start=1):
        line(ax, (x, belt_y), (x, exit_y))
        named_box(ax, (x, belt_y), f"Р({indexed('C', str(i))})")
        named_box(ax, (x, robot_y), indexed("D", str(i)))
        named_box(ax, (x, split_y), f"Р({indexed('D', str(i))})")
    line(ax, (xs[0], belt_y), (right, belt_y), (right, return_y))
    line(ax, (right, return_y), (left, return_y), (left, belt_y), (xs[0], belt_y))
    for i, x in enumerate(xs[:-1], start=2):
        named_box(ax, (x + step / 2, belt_y), indexed("C", str(i)))
    named_box(ax, (middle, return_y), indexed("C", "1"))
    named_box(ax, (middle, exit_y), "Вихід", width=xs[-1] - xs[0] + 1.2)
    source_x = xs[0] + step / 2
    line(ax, (source_x, belt_y - height / 2), (source_x, split_y))
    line(ax, (xs[0], robot_y), (source_x, robot_y))
    named_box(ax, (source_x, robot_y), "Р(S)")
    named_box(ax, (source_x, split_y), "S")
    save(fig, "petri_conveyor")


def main() -> None:
    icons()
    source_object()
    system_object()
    branching_object()
    identification()
    trace_model()
    conveyor_model()


if __name__ == "__main__":
    main()
