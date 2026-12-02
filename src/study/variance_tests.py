"""Критерії, що порівнюють групи спостережень: Фішера, Кохрена та Велча."""

from __future__ import annotations

import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from scipy import stats

SIGNIFICANCE = 0.05


@dataclass(frozen=True)
class AnovaResult:
    """``s`` — суми квадратів відхилень, ``d`` — відповідні дисперсії."""

    levels: int
    runs: int
    means: list[float]
    s_factor: float
    s_residual: float
    d_factor: float
    d_residual: float
    f: float
    f_critical: float

    @property
    def significant(self) -> bool:
        return self.f > self.f_critical


def one_way_anova(groups: Sequence[Sequence[float]]) -> AnovaResult:
    """``groups[j]`` — результати p прогонів на j-му з q рівнів фактора."""
    q, p = len(groups), len(groups[0])
    if any(len(group) != p for group in groups):
        raise ValueError("на кожному рівні має бути однакова кількість прогонів")
    data = np.asarray(groups, dtype=float)
    means = data.mean(axis=1)
    s_factor = p * float(((means - means.mean()) ** 2).sum())
    s_residual = float(((data - means[:, np.newaxis]) ** 2).sum())
    d_factor = s_factor / (q - 1)
    d_residual = s_residual / (q * (p - 1))
    return AnovaResult(
        levels=q,
        runs=p,
        means=means.tolist(),
        s_factor=s_factor,
        s_residual=s_residual,
        d_factor=d_factor,
        d_residual=d_residual,
        f=d_factor / d_residual,
        f_critical=float(stats.f.ppf(1 - SIGNIFICANCE, q - 1, q * (p - 1))),
    )


@dataclass(frozen=True)
class CochranResult:
    g: float
    critical: float

    @property
    def homogeneous(self) -> bool:
        return self.g < self.critical


def cochran_test(groups: Sequence[Sequence[float]]) -> CochranResult:
    if len({len(group) for group in groups}) != 1:
        raise ValueError("критерій Кохрена потребує груп однакового розміру")
    variances = [statistics.variance(group) for group in groups]
    return CochranResult(
        g=max(variances) / sum(variances),
        critical=cochran_critical(len(groups), len(groups[0]) - 1),
    )


def cochran_critical(groups: int, degrees: int) -> float:
    """Критичне значення через квантиль розподілу Фішера."""
    f = stats.f.ppf(1 - SIGNIFICANCE / groups, degrees, (groups - 1) * degrees)
    return float(f / (f + groups - 1))


@dataclass(frozen=True)
class WelchResult:
    f: float
    p_value: float

    @property
    def significant(self) -> bool:
        return self.p_value < SIGNIFICANCE


def welch_anova(groups: Sequence[Sequence[float]]) -> WelchResult:
    result = stats.f_oneway(*groups, equal_var=False)
    return WelchResult(f=float(result.statistic), p_value=float(result.pvalue))


@dataclass(frozen=True)
class PairComparison:
    difference: float
    t: float
    p_value: float
    alpha: float

    @property
    def significant(self) -> bool:
        return self.p_value < self.alpha


def pairwise_welch(
    groups: Mapping[str, Sequence[float]],
) -> dict[tuple[str, str], PairComparison]:
    """Рівень значущості поділено на кількість пар (поправка Бонферроні)."""
    pairs = list(combinations(groups, 2))
    alpha = SIGNIFICANCE / len(pairs)
    return {(a, b): _compare_pair(groups[a], groups[b], alpha) for a, b in pairs}


def _compare_pair(
    first: Sequence[float], second: Sequence[float], alpha: float
) -> PairComparison:
    result = stats.ttest_ind(first, second, equal_var=False)
    return PairComparison(
        difference=statistics.fmean(first) - statistics.fmean(second),
        t=float(result.statistic),
        p_value=float(result.pvalue),
        alpha=alpha,
    )
