"""Спільні примітиви схем; одиниця координат — один сантиметр на папері."""

from __future__ import annotations

from itertools import pairwise

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from tools.style import CM

LINE = 1.0
FONT = 10
SMALL_FONT = 9
Point = tuple[float, float]


def canvas(width: float, height: float):
    fig = plt.figure(figsize=(width * CM, height * CM))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    ax.axis("off")
    return fig, ax


def line(ax, *points: Point, style: str = "-") -> None:
    for start, end in pairwise(points):
        ax.plot(
            *zip(start, end, strict=True), color="black", lw=LINE, ls=style, zorder=1
        )


def arrow(ax, *points: Point, style: str = "-") -> None:
    """Ламана з вістрям на останньому відрізку."""
    line(ax, *points[:-1], style=style)
    ax.add_patch(
        FancyArrowPatch(
            points[-2],
            points[-1],
            arrowstyle="-|>",
            mutation_scale=10,
            lw=LINE,
            color="black",
            linestyle=style,
            shrinkA=0,
            shrinkB=0,
        )
    )


def text(ax, at: Point, value: str, *, size: float = FONT, **options) -> None:
    ax.text(*at, value, fontsize=size, **{"ha": "center", "va": "center"} | options)


def rounded_box(
    ax,
    center: Point,
    width: float,
    height: float,
    *,
    rounding: float = 0.18,
    color: str = "white",
) -> None:
    x, y = center
    ax.add_patch(
        FancyBboxPatch(
            (x - width / 2, y - height / 2),
            width,
            height,
            boxstyle=f"round,pad=0,rounding_size={rounding}",
            facecolor=color,
            edgecolor="black",
            lw=LINE,
            zorder=2,
        )
    )
