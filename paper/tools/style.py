"""Спільний стиль рисунків записки: Times New Roman, чорно-сірі лінії, PDF."""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "paper" / "media" / "generated"
GENERATED = ROOT / "paper" / "generated"

CM = 1 / 2.54
TEXT_WIDTH = 17 * CM

plt.rcParams.update(
    {
        "font.family": "Times New Roman",
        "font.size": 11,
        "mathtext.fontset": "stix",
        "axes.titlesize": 11,
        "axes.labelsize": 11,
        "legend.fontsize": 10,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "axes.formatter.use_locale": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.03,
        "pdf.fonttype": 42,
    }
)


def decimal_comma(axis) -> None:
    """Десяткова кома в підписах осей."""
    from matplotlib.ticker import FuncFormatter

    def formatter(value, _position):
        text = f"{value:g}"
        return text.replace(".", ",").replace("-", "−")

    axis.set_major_formatter(FuncFormatter(formatter))


def grouped(value: float) -> str:
    """Ціле число; розряди чисел від 10 000 відокремлено вузьким пробілом."""
    return f"{value:,.0f}".replace(",", "\u2009") if value >= 10_000 else f"{value:.0f}"


def save(fig, name: str) -> Path:
    MEDIA.mkdir(parents=True, exist_ok=True)
    path = MEDIA / f"{name}.pdf"
    fig.savefig(path)
    plt.close(fig)
    return path
