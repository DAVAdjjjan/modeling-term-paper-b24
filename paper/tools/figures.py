"""Графіки результатів експериментального дослідження (розділ 4)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MultipleLocator

from qnet import estimate
from study.common import load
from tools.style import CM, TEXT_WIDTH, decimal_comma, grouped, save

POLICY_LABELS = {
    "circulate": "повторний\nобхід",
    "wait-at-last": "очікування\nбіля останнього",
    "wait-at-first": "очікування\nбіля першого",
}


CURVE_STYLES = [
    ("black", "-"),
    ("black", "--"),
    ("black", ":"),
    ("0.55", "-"),
    ("0.55", "--"),
    ("0.55", "-."),
]
"""Стилі кривих пробних прогонів, які розрізняються й у чорно-білому друці."""

REFERENCE = {"color": "0.2", "ls": (0, (14, 4)), "lw": 0.8}
"""Допоміжні лінії: межа точності та тривалість прогону."""


def transient() -> None:
    data = load("conditions")
    pilot, ensemble = data["pilot"], data["ensemble"]

    times = np.asarray(pilot["times"])
    curves = np.asarray(pilot["curves"])
    fig, (upper, lower) = plt.subplots(
        2, 1, figsize=(TEXT_WIDTH, 10 * CM), sharex=True, height_ratios=(3, 2)
    )
    for k, (curve, (color, style)) in enumerate(
        zip(curves, CURVE_STYLES, strict=True), start=1
    ):
        upper.plot(times, curve, color=color, ls=style, lw=1, label=f"прогін {k}")
    upper.set_ylabel("W(t), хв")
    upper.legend(
        ncol=2, loc="upper left", bbox_to_anchor=(0.12, 1), fontsize=9, frameon=False
    )
    spread = curves.max(axis=0) - curves.min(axis=0)
    lower.plot(times, spread, color="black", lw=1)
    lower.axhline(pilot["epsilon"], **REFERENCE)
    epsilon = f"ε = {pilot['epsilon']:.3f} хв".replace(".", ",")
    lower.text(times[-1], pilot["epsilon"], epsilon, ha="right", va="bottom")
    lower.set_ylabel("Найбільша\nрізниця W(t), хв")
    lower.set_ylim(0, None)
    lower.set_xlabel("Модельний час t, хв")
    lower.set_xlim(0, times[-1])
    lower.xaxis.set_major_formatter(FuncFormatter(lambda t, _p: grouped(t)))
    for ax in (upper, lower):
        ax.axvline(pilot["T"], **REFERENCE)
        decimal_comma(ax.yaxis)
    top = lower.get_ylim()[1]
    lower.text(pilot["T"], top, f" T = {grouped(pilot['T'])} хв", va="top")
    fig.tight_layout()
    save(fig, "transient_runs")

    fig, ax = plt.subplots(figsize=(TEXT_WIDTH, 6 * CM))
    ax.plot(
        ensemble["times"],
        ensemble["mean"],
        color="black",
        lw=1.1,
        label="середнє за прогонами",
    )
    ax.axhline(ensemble["steady"], color="0.4", ls=":", lw=1, label="стале значення")
    ax.axhline(
        ensemble["steady_share"] * ensemble["steady"],
        color="0.6",
        ls="--",
        lw=0.8,
        label=f"{ensemble['steady_share']:.0%} сталого значення".replace("%", " %"),
    )
    ax.axvline(data["chosen"]["warmup"], color="black", ls="--", lw=0.9)
    ax.text(
        data["chosen"]["warmup"],
        1,
        f"відкинуто {data['chosen']['warmup']:g} хв ",
        fontsize=10,
        ha="right",
        va="bottom",
    )
    ax.set_xlabel("Модельний час t, хв")
    ax.set_ylabel(r"$\bar{N}$(t), дет.")
    ax.set_xlim(0, ensemble["times"][-1])
    ax.set_ylim(0, None)
    ax.legend(loc="lower right", frameon=False)
    fig.tight_layout()
    save(fig, "transient_ensemble")


def anova() -> None:
    data = load("anova")
    fig, axes = plt.subplots(1, 2, figsize=(TEXT_WIDTH, 6.5 * CM))
    responses = (
        ("time_on_site", "Час перебування W, хв"),
        ("productivity", "Продуктивність, дет./хв"),
    )
    for ax, (key, label) in zip(axes, responses, strict=True):
        groups = data["responses"][key]["observations"]
        names = list(groups)
        values = [np.asarray(groups[name]) for name in names]
        means = [v.mean() for v in values]
        half = [estimate(list(v)).half_width for v in values]
        ax.errorbar(
            range(len(names)), means, yerr=half, fmt="o", color="black", capsize=4, lw=1
        )
        ax.set_xticks(range(len(names)), [POLICY_LABELS[n] for n in names], fontsize=8)
        ax.set_ylabel(label)
        ax.set_xlim(-0.5, len(names) - 0.5)
        ax.set_xlabel("Правило руху деталі")
        decimal_comma(ax.yaxis)
    fig.tight_layout()
    save(fig, "anova")


def regression() -> None:
    analysis = load("regression")["analysis"]
    names = [
        rf"b$_\mathregular{{{index}}}$"
        for index in ("1", "2", "3", "12", "13", "23", "123")
    ]
    positions = range(len(names))
    fig, (left, right) = plt.subplots(1, 2, figsize=(TEXT_WIDTH, 6 * CM))
    left.bar(positions, analysis["coefficients"][1:], color="0.35", width=0.6)
    left.axhline(0, color="black", lw=0.6)
    left.set_ylabel("Значення коефіцієнта, хв")
    left.yaxis.set_major_locator(MultipleLocator(0.1))
    decimal_comma(left.yaxis)
    right.bar(positions, analysis["student_t"][1:], color="0.35", width=0.6)
    critical = analysis["student_critical"]
    label = rf"t$_\mathregular{{кр}}$ = {critical:.3f}".replace(".", ",")
    right.axhline(critical, color="black", ls="--", lw=0.9, label=label)
    right.legend(frameon=False)
    right.set_yscale("log")
    right.set_ylim(1, None)
    right.set_ylabel("Критерій Стьюдента t")
    right.yaxis.set_major_formatter(FuncFormatter(lambda t, _p: f"{t:g}"))
    for ax in (left, right):
        ax.set_xticks(positions, names)
        ax.set_xlabel("Коефіцієнт рівняння")
    fig.tight_layout()
    save(fig, "regression")


def optimization() -> None:
    data = load("optimization")
    variants = [v for v in data["variants"] if v["feasible"]]
    robots = sorted({v["robots"] for v in variants})
    places = sorted({v["places"] for v in variants})
    fig, axes = plt.subplots(1, 2, figsize=(TEXT_WIDTH, 6.5 * CM))
    markers = ["o", "s", "^", "D"]
    for marker, m in zip(markers, places, strict=False):
        row = sorted(
            (v for v in variants if v["places"] == m), key=lambda v: v["robots"]
        )
        n = [v["robots"] for v in row]
        axes[0].plot(
            n,
            [v["cost"] for v in row],
            marker=marker,
            color="black",
            lw=0.9,
            ms=4,
            label=f"m = {m}",
        )
        axes[1].plot(
            n,
            [v["time_on_site"]["mean"] for v in row],
            marker=marker,
            color="black",
            lw=0.9,
            ms=4,
            label=f"m = {m}",
        )
    best = data["best"]
    axes[0].plot(best["robots"], best["cost"], "o", ms=11, mfc="none", color="black")
    axes[0].set_ylabel("Витрати C, у.о./год")
    axes[1].set_ylabel("Час перебування W, хв")
    axes[1].yaxis.set_major_locator(MultipleLocator(1))
    for ax in axes:
        ax.set_xlabel("Кількість роботів n")
        ax.set_xticks(robots)
        decimal_comma(ax.yaxis)
    fig.legend(
        *axes[0].get_legend_handles_labels(), loc="upper center", ncol=4, frameon=False
    )
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    save(fig, "optimization")


def performance() -> None:
    data = load("performance")
    fig, ax = plt.subplots(figsize=(TEXT_WIDTH, 6.5 * CM))
    for calendar, style, label in (
        ("heap", "o-", "двійкова купа"),
        ("scan", "s--", "перегляд усіх подій"),
    ):
        rows = [r for r in data["rows"] if r["calendar"] == calendar]
        ax.plot(
            [r["robots"] for r in rows],
            [r["microseconds_per_event"] for r in rows],
            style,
            color="black",
            lw=1,
            ms=4,
            label=label,
        )
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlabel("Кількість роботів n")
    ax.set_ylabel("Час на одну подію, мкс")
    ax.set_xticks([r["robots"] for r in data["rows"] if r["calendar"] == "heap"])
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:g}"))
    ax.legend(frameon=False)
    fig.tight_layout()
    save(fig, "performance")


def main() -> None:
    for build in (transient, anova, regression, optimization, performance):
        try:
            build()
        except FileNotFoundError as error:
            print(f"пропущено {build.__name__}: {error}")


if __name__ == "__main__":
    main()
