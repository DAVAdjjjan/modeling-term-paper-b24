"""Схеми концептуальної моделі: процес проходження запиту та ділянка з роботами."""

from __future__ import annotations

from dataclasses import dataclass

from matplotlib.patches import Ellipse, Polygon, Rectangle

from tools.canvas import LINE, SMALL_FONT, Point, arrow, canvas, line, rounded_box, text
from tools.style import save


@dataclass(frozen=True)
class Node:
    """Вершина схеми процесу з точками прикріплення стрілок."""

    x: float
    y: float
    width: float
    height: float

    @property
    def center(self) -> Point:
        return self.x, self.y

    @property
    def top(self) -> Point:
        return self.x, self.y + self.height / 2

    @property
    def bottom(self) -> Point:
        return self.x, self.y - self.height / 2

    @property
    def left(self) -> Point:
        return self.x - self.width / 2, self.y

    @property
    def right(self) -> Point:
        return self.x + self.width / 2, self.y


def action(ax, x: float, y: float, label: str) -> Node:
    node = Node(x, y, 3.9, 0.5 + 0.45 * (1 + label.count("\n")))
    rounded_box(ax, node.center, node.width, node.height)
    text(ax, node.center, label)
    return node


def decision(ax, x: float, y: float, label: str) -> Node:
    node = Node(x, y, 4.2, 1.6)
    corners = [node.top, node.right, node.bottom, node.left]
    ax.add_patch(Polygon(corners, fill=False, lw=LINE))
    text(ax, node.center, label)
    return node


def terminal(ax, x: float, y: float, label: str, *, final: bool = True) -> Node:
    node = Node(x, y, 3.6, 1.1)
    ax.add_patch(
        Ellipse(
            node.center, node.width, node.height, fill=False, lw=2 if final else LINE
        )
    )
    text(ax, node.center, label)
    return node


def down(ax, start: Node, end: Node, label: str = "") -> None:
    arrow(ax, start.bottom, end.top)
    y = (start.bottom[1] + end.top[1]) / 2
    text(ax, (start.x + 0.15, y), label, size=SMALL_FONT, ha="left")


def across(ax, start: Node, end: Node, label: str) -> None:
    arrow(ax, start.right, end.left)
    x = (start.right[0] + end.left[0]) / 2
    text(ax, (x, start.y + 0.25), label, size=SMALL_FONT)


def wait_for_route(ax, choice: Node, held: Node) -> None:
    """Запит чекає у вершині ``held``, доки один з маршрутів не відкриється."""
    shift = 0.25
    edge = choice.right[0] - choice.width / 2 * shift / (choice.height / 2)
    middle = (choice.right[0] + held.left[0]) / 2
    upper, lower = choice.y + shift, choice.y - shift
    arrow(ax, (edge, upper), (held.left[0], upper))
    text(ax, (middle, upper + 0.22), "ні", size=SMALL_FONT)
    arrow(ax, (held.left[0], lower), (edge, lower))
    text(ax, (middle, lower - 0.42), "маршрут\nвідкрився", size=SMALL_FONT)


def process() -> None:
    fig, ax = canvas(16.4, 15.1)
    ax.set_ylim(0.15, 15.25)
    main, side, far = 3.5, 9.6, 14.5
    arrival = terminal(ax, main, 14.6, "надходження\nзапиту ззовні", final=False)
    source_choice = decision(ax, main, 12.8, "є відкритий\nмаршрут?")
    stopped = action(ax, side, 12.8, "джерело зупинене\n(t$_\\mathregular{0}$ = ∞)")
    source_route = action(ax, main, 10.75, "вибір за пріоритетом\nабо ймовірністю")
    onward = decision(ax, main, 8.7, "маршрут веде\nдо СМО?")
    left = terminal(ax, side, 8.7, "вихід з мережі")
    free = decision(ax, main, 6.5, "є вільний\nпристрій?")
    space = decision(ax, side, 6.5, "є місце\nу черзі?")
    refused = terminal(ax, far, 6.5, "відмова")
    waiting = action(ax, side, 4.7, "очікування в черзі")
    service = action(ax, main, 4.7, "обробка в пристрої")
    system_choice = decision(ax, main, 3.0, "є відкритий\nмаршрут?")
    held = action(ax, side, 3.0, "пристрій утримує\nзапит (K = 2)")
    system_route = action(ax, main, 0.95, "вибір за пріоритетом\nабо ймовірністю")

    down(ax, arrival, source_choice)
    wait_for_route(ax, source_choice, stopped)
    down(ax, source_choice, source_route, "так")
    down(ax, source_route, onward)
    across(ax, onward, left, "ні")
    down(ax, onward, free, "так")
    across(ax, free, space, "ні")
    across(ax, space, refused, "ні")
    down(ax, free, service, "так")
    down(ax, space, waiting, "так")
    arrow(ax, waiting.left, service.right)
    between = (waiting.left[0] + service.right[0]) / 2
    text(ax, (between, service.y + 0.45), "пристрій\nзвільнився", size=SMALL_FONT)
    down(ax, service, system_choice)
    wait_for_route(ax, system_choice, held)
    down(ax, system_choice, system_route, "так")
    loop = 0.5
    arrow(ax, system_route.left, (loop, system_route.y), (loop, onward.y), onward.left)
    save(fig, "process")


def conveyor(robots: int = 5) -> None:
    fig, ax = canvas(15.2, 7.1)
    ax.set_ylim(0.5, 7.6)
    first, step, belt_y = 2.9, 2.6, 3.0
    belt_left, belt_right = 1.7, first + step * (robots - 1) + 1.0
    ax.add_patch(
        Rectangle(
            (belt_left, belt_y - 0.35),
            belt_right - belt_left,
            0.7,
            fill=False,
            lw=LINE,
            hatch="////",
            edgecolor="0.55",
        )
    )
    middle = (belt_left + belt_right) / 2
    text(ax, (middle, belt_y - 0.8), "рух стрічки: 0,5 хв між сусідніми роботами  →")
    arrow(ax, (0.1, belt_y), (belt_left, belt_y))
    text(ax, (0.8, belt_y + 0.6), "деталі,\n4 дет./хв", size=SMALL_FONT)
    for i in range(robots):
        x = first + step * i
        ax.add_patch(
            Rectangle((x - 0.3, 4.2), 0.6, 0.6, fill=False, lw=LINE, linestyle="--")
        )
        rounded_box(ax, (x, 5.9), 1.7, 0.9, rounding=0.02)
        text(ax, (x, 5.9), f"робот {i + 1}")
        arrow(ax, (x, belt_y + 0.35), (x, 4.2))
        arrow(ax, (x, 4.8), (x, 5.45))
        arrow(ax, (x, 6.35), (x, 7.0))
    text(ax, (first + 0.4, 4.5), "місце\nочікування", size=SMALL_FONT, ha="left")
    text(ax, (middle, 7.3), "оброблені деталі залишають ділянку")
    line(ax, (belt_right, belt_y), (belt_right + 0.6, belt_y))
    arrow(
        ax,
        (belt_right + 0.6, belt_y),
        (belt_right + 0.6, 1.1),
        (1.2, 1.1),
        (1.2, belt_y),
    )
    text(ax, (middle, 0.75), "повернення деталі на початок стрічки: 3 хв")
    save(fig, "conveyor_concept")


def main() -> None:
    process()
    conveyor()


if __name__ == "__main__":
    main()
