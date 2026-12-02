"""Повний факторний експеримент 2^k і рівняння регресії."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import chain, combinations, product

import numpy as np
from scipy import stats

from study.variance_tests import SIGNIFICANCE, cochran_test

Term = tuple[int, ...]
"""Номери факторів, добуток яких утворює доданок; () — вільний член."""


@dataclass(frozen=True)
class FactorialResult:
    terms: list[Term]
    runs: int
    means: list[float]
    variances: list[float]
    cochran_g: float
    cochran_critical: float
    reproducibility: float
    coefficients: list[float]
    student_t: list[float]
    student_critical: float
    fisher_f: float
    fisher_critical: float

    @property
    def reproducible(self) -> bool:
        return self.cochran_g < self.cochran_critical

    @property
    def significant(self) -> list[bool]:
        return [t > self.student_critical for t in self.student_t]

    @property
    def coefficient_std(self) -> float:
        return math.sqrt(self.reproducibility / (len(self.means) * self.runs))

    @property
    def adequate(self) -> bool | None:
        """``None``, якщо всі коефіцієнти значущі й ступенів вільності не лишилось."""
        if math.isinf(self.fisher_critical):
            return None
        return self.fisher_f < self.fisher_critical


def factor_levels(factors: int) -> list[list[int]]:
    """Перший фактор чергує рівні −1 і +1, кожен наступний — удвічі рідше."""
    return [list(reversed(row)) for row in product((-1, 1), repeat=factors)]


def factorial_design(factors: int) -> tuple[list[list[int]], list[Term]]:
    """Матриця планування та доданок рівняння для кожного її стовпчика."""
    terms = list(_subsets(tuple(range(factors))))
    design = [
        [math.prod(row[i] for i in term) for term in terms]
        for row in factor_levels(factors)
    ]
    return design, terms


def full_factorial(observations: Sequence[Sequence[float]]) -> FactorialResult:
    """``observations[j]`` — результати p прогонів j-го експерименту плану."""
    design, terms = factorial_design(_factor_count(len(observations)))
    x = np.asarray(design, dtype=float)
    data = np.asarray(observations, dtype=float)
    experiments, runs = data.shape
    error_degrees = experiments * (runs - 1)

    means, variances = data.mean(axis=1), data.var(axis=1, ddof=1)
    reproducibility = float(variances.mean())
    homogeneity = cochran_test(observations)

    coefficients = x.T @ means / experiments
    coefficient_std = math.sqrt(reproducibility / (experiments * runs))
    student = np.abs(coefficients) / coefficient_std
    student_critical = float(stats.t.ppf(1 - SIGNIFICANCE / 2, error_degrees))

    # Адекватність рівняння, у якому залишено лише значущі коефіцієнти.
    kept = student > student_critical
    adequacy_degrees = experiments - int(kept.sum())
    residuals = means - x[:, kept] @ coefficients[kept]
    adequacy = _adequacy_variance(residuals, adequacy_degrees, runs)

    return FactorialResult(
        terms=terms,
        runs=runs,
        means=means.tolist(),
        variances=variances.tolist(),
        cochran_g=homogeneity.g,
        cochran_critical=homogeneity.critical,
        reproducibility=reproducibility,
        coefficients=coefficients.tolist(),
        student_t=student.tolist(),
        student_critical=student_critical,
        fisher_f=adequacy / reproducibility,
        fisher_critical=_fisher_critical(adequacy_degrees, error_degrees),
    )


def natural_coefficients(
    coefficients: Sequence[float],
    terms: Sequence[Term],
    centers: Sequence[float],
    half_ranges: Sequence[float],
) -> dict[Term, float]:
    """Переводить рівняння з нормованих xi = (Xi − Xi0)/Δi у натуральні змінні Xi.

    b·x1·x2 = b/(Δ1Δ2)·(X1 − X10)·(X2 − X20). Після розкриття дужок кожній
    підмножині множників відповідає доданок: з її дужок береться Xi, з решти — −Xi0.
    """
    result: dict[Term, float] = defaultdict(float)
    for coefficient, term in zip(coefficients, terms, strict=True):
        scaled = coefficient * math.prod(1 / half_ranges[i] for i in term)
        for variables in _subsets(term):
            constants = [i for i in term if i not in variables]
            result[variables] += scaled * math.prod(-centers[i] for i in constants)
    return dict(result)


def _subsets(term: Term) -> Iterator[Term]:
    sizes = range(len(term) + 1)
    return chain.from_iterable(combinations(term, size) for size in sizes)


def _factor_count(experiments: int) -> int:
    factors = round(math.log2(experiments)) if experiments else 0
    if experiments < 2 or 2**factors != experiments:
        raise ValueError(
            f"кількість експериментів плану має бути 2^k, отримано {experiments}"
        )
    return factors


def _adequacy_variance(residuals: np.ndarray, degrees: int, runs: int) -> float:
    if degrees == 0:
        return 0.0
    return float(runs * (residuals**2).sum() / degrees)


def _fisher_critical(adequacy_degrees: int, error_degrees: int) -> float:
    if adequacy_degrees == 0:
        return math.inf
    return float(stats.f.ppf(1 - SIGNIFICANCE, adequacy_degrees, error_degrees))
