"""UML-діаграми класів програми (Graphviz, розміщення класів задано явно)."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from html import escape

from tools.style import MEDIA

POINTS_PER_CM = 72 / 2.54
FONT = 'fontname="Times New Roman,Times", fontsize=10'
HEADER = f"""digraph classes {{
  graph [splines=line, margin=0];
  node  [shape=plain, {FONT}];
  edge  [{FONT}, arrowsize=0.7];
"""


@dataclass(frozen=True)
class UmlClass:
    name: str
    at: tuple[float, float]
    """Центр прямокутника, см."""
    attributes: tuple[str, ...] = ()
    methods: tuple[str, ...] = ()
    stereotype: str = ""

    def to_dot(self) -> str:
        title = f"<b>{escape(self.name)}</b>"
        if self.stereotype:
            title = f"«{self.stereotype}»<br/>{title}"
        rows = [f"<tr><td>{title}</td></tr>"]
        for members in (self.attributes, self.methods):
            if members:
                lines = "".join(f'{escape(m)}<br align="left"/>' for m in members)
                rows += ["<hr/>", f'<tr><td align="left">{lines}</td></tr>']
        table = 'border="1" cellborder="0" cellspacing="0" cellpadding="3"'
        x, y = (c * POINTS_PER_CM for c in self.at)
        label = f"<<table {table}>{''.join(rows)}</table>>"
        return f'  {self.name} [pos="{x:.1f},{y:.1f}!", label={label}];\n'


def relation(
    first: str,
    second: str,
    *,
    first_end: str = "none",
    second_end: str = "none",
    style: str = "solid",
    multiplicity: str = "",
    label_distance: float = 1.6,
) -> str:
    attributes = {
        "dir": "both",
        "arrowtail": first_end,
        "arrowhead": second_end,
        "style": style,
        "headlabel": multiplicity,
        "labeldistance": str(label_distance),
        "labelangle": "35",
    }
    listed = ", ".join(f'{key}="{value}"' for key, value in attributes.items())
    return f"  {first} -> {second} [{listed}];\n"


def composition(
    whole: str, part: str, multiplicity: str = "", label_distance: float = 1.6
) -> str:
    return relation(
        whole,
        part,
        first_end="diamond",
        multiplicity=multiplicity,
        label_distance=label_distance,
    )


def aggregation(whole: str, part: str, multiplicity: str = "") -> str:
    return relation(whole, part, first_end="odiamond", multiplicity=multiplicity)


def association(source: str, target: str, multiplicity: str = "") -> str:
    return relation(source, target, second_end="vee", multiplicity=multiplicity)


def dependency(source: str, target: str) -> str:
    return relation(source, target, second_end="vee", style="dashed")


def realization(implementation: str, protocol: str) -> str:
    return relation(protocol, implementation, first_end="empty", style="dashed")


def render(name: str, classes: Iterable[UmlClass], relations: Iterable[str]) -> None:
    dot = shutil.which("dot")
    if dot is None:
        raise RuntimeError("для діаграм класів потрібен Graphviz (команда dot)")
    graph = HEADER + "".join(c.to_dot() for c in classes) + "".join(relations) + "}\n"
    MEDIA.mkdir(parents=True, exist_ok=True)
    output = str(MEDIA / f"{name}.pdf")
    subprocess.run(
        [dot, "-Kneato", "-n2", "-Tpdf", "-o", output], input=graph.encode(), check=True
    )


def petri() -> None:
    """Основні класи рушія Петрі-об'єктної моделі."""
    render(
        "uml_petri",
        [
            UmlClass(
                "PetriObjectModel",
                (8.4, 11.5),
                ("time: float", "events_processed: int"),
                ("advance(until)", "reset_statistics()"),
            ),
            UmlClass(
                "EventCalendar",
                (2.9, 11.5),
                methods=("schedule(time, action)", "pop_due(until): Event | None"),
                stereotype="protocol",
            ),
            UmlClass("CandidateSet", (14.0, 11.5), (), ("add(obj)", "pop_random()")),
            UmlClass("HeapCalendar", (1.4, 8.5)),
            UmlClass("ScanCalendar", (4.5, 8.5)),
            UmlClass(
                "PetriObject",
                (8.4, 7.8),
                ("name: str",),
                (
                    "choose(time): Transition | None",
                    "watched_places()",
                    "check_moments()",
                ),
            ),
            UmlClass(
                "Transition",
                (7.2, 2.5),
                (
                    "name: str",
                    "inputs, outputs",
                    "delay: Delay (d)",
                    "priority: int (r)",
                    "probability: float (b)",
                    "exit_times: list[float] (E)",
                    "busy_channels: TimeWeighted",
                    "started: int",
                ),
                ("enabled(time): bool", "start(time, rng)", "finish(time)"),
            ),
            UmlClass("Arc", (11.6, 3.3), ("weight: int (k)",)),
            UmlClass(
                "Place",
                (15.0, 5.0),
                (
                    "name: str",
                    "tokens: int (M)",
                    "marking: TimeWeighted",
                    "deposited: int",
                ),
                ("put(time, count)", "take(time, count)"),
            ),
            UmlClass(
                "Guard",
                (2.2, 4.4),
                ("places", "time_points"),
                ("allows(time): bool",),
                stereotype="protocol",
            ),
            UmlClass(
                "Delay",
                (2.2, 1.1),
                ("mean: float",),
                ("sample(rng): float",),
                stereotype="protocol",
            ),
            UmlClass(
                "TimeWeighted",
                (13.2, 0.8),
                ("value: float",),
                ("update(time, value)", "mean(time)", "peak(time)"),
            ),
        ],
        [
            composition("PetriObjectModel", "EventCalendar"),
            composition("PetriObjectModel", "CandidateSet"),
            association("CandidateSet", "PetriObject", "*"),
            realization("HeapCalendar", "EventCalendar"),
            realization("ScanCalendar", "EventCalendar"),
            aggregation("PetriObjectModel", "PetriObject", "1..*"),
            aggregation("PetriObject", "Transition", "*"),
            aggregation("PetriObject", "Place", "1..*"),
            composition("Transition", "Arc", "*"),
            association("Arc", "Place"),
            association("Transition", "Guard", "0..1"),
            association("Transition", "Delay"),
            composition("Transition", "TimeWeighted"),
            composition("Place", "TimeWeighted"),
        ],
    )


def qnet() -> None:
    """Основні класи опису мережі МО та її конструювання з Петрі-об'єктів."""
    render(
        "uml_qnet",
        [
            UmlClass("PetriObjectModel", (2.0, 12.6)),
            UmlClass(
                "NetworkState",
                (2.0, 10.6),
                methods=("queue(X), busy(X), …",),
                stereotype="protocol",
            ),
            UmlClass(
                "Simulation",
                (8.2, 11.4),
                ("time: float",),
                (
                    "run(until, warmup): NetworkResult",
                    "advance(until)",
                    "result(): NetworkResult",
                    "queue(X), busy(X), free(X), …",
                ),
            ),
            UmlClass("NetworkResult", (14.1, 12.6), ("throughput, …",)),
            UmlClass(
                "Network", (14.1, 10.2), ("name: str",), ("system(name)", "elements()")
            ),
            UmlClass(
                "RouteGuard",
                (2.0, 7.4),
                ("places", "time_points"),
                ("allows(time): bool",),
            ),
            UmlClass("construct", (6.1, 7.4), stereotype="function"),
            UmlClass("NetworkParts", (9.9, 7.4), ("exit: Place",)),
            UmlClass(
                "elements",
                (5.5, 4.6),
                methods=("build_source()", "build_system()", "build_branching()"),
                stereotype="module",
            ),
            UmlClass("Source", (12.6, 7.4), ("interval: Delay",)),
            UmlClass(
                "ServiceSystem",
                (15.6, 7.4),
                ("service: Delay", "channels (c)", "capacity (max)"),
            ),
            UmlClass("Guard", (1.2, 4.6), stereotype="protocol"),
            UmlClass("SourceNet", (8.4, 4.6), ("output, …",)),
            UmlClass("SystemNet", (11.6, 4.6), ("entry, output, …",)),
            UmlClass("PetriObject", (9.8, 2.6)),
            UmlClass(
                "Condition",
                (4.9, 1.2),
                ("text: str", "time_points"),
                ("holds(state, time): bool",),
            ),
            UmlClass(
                "Route", (14.2, 1.2), ("target: str", "probability (b)", "priority (r)")
            ),
        ],
        [
            composition("Simulation", "PetriObjectModel"),
            realization("Simulation", "NetworkState"),
            dependency("Simulation", "NetworkResult"),
            association("Simulation", "Network"),
            dependency("Simulation", "construct"),
            composition("Simulation", "NetworkParts"),
            dependency("construct", "NetworkParts"),
            dependency("construct", "elements"),
            dependency("elements", "PetriObject"),
            dependency("construct", "RouteGuard"),
            association("RouteGuard", "NetworkState"),
            realization("RouteGuard", "Guard"),
            association("RouteGuard", "Condition"),
            composition("NetworkParts", "SourceNet", "1..*"),
            composition("NetworkParts", "SystemNet", "*"),
            composition("NetworkParts", "PetriObject", "1..*", label_distance=3.2),
            association("SourceNet", "PetriObject"),
            association("SystemNet", "PetriObject"),
            composition("Network", "Source", "1..*"),
            composition("Network", "ServiceSystem", "*"),
            composition("Source", "Route", "1..*"),
            composition("ServiceSystem", "Route", "1..*"),
            association("Route", "Condition", "0..1"),
        ],
    )


def main() -> None:
    petri()
    qnet()


if __name__ == "__main__":
    main()
