"""Статистична обробка на прикладах з відомими відповідями."""

import pytest

from study.factorial import (
    factor_levels,
    full_factorial,
    natural_coefficients,
)
from study.variance_tests import (
    cochran_critical,
    cochran_test,
    one_way_anova,
    pairwise_welch,
    welch_anova,
)


def test_one_way_anova_two_levels():
    result = one_way_anova([[3, 5, 4, 1], [4, 1, 6, 6]])
    assert result.s_factor == pytest.approx(2.0)
    assert result.s_residual == pytest.approx(25.5)
    assert result.f == pytest.approx(0.4706, abs=1e-4)
    assert not result.significant


def test_full_factorial_coefficients():
    """Повний план 2³ з відомими коефіцієнтами рівняння регресії."""
    table = {
        (-1, -1, 1): 8, (-1, 1, -1): 32, (1, -1, -1): 16, (1, 1, 1): 24,
        (-1, -1, -1): 8, (-1, 1, 1): 24, (1, -1, 1): 16, (1, 1, -1): 48,
    }  # fmt: skip
    observations = [
        [table[tuple(levels)] - 1, table[tuple(levels)] + 1]
        for levels in factor_levels(3)
    ]
    result = full_factorial(observations)
    assert result.coefficients == pytest.approx([22, 4, 10, -4, 0, -2, -4, -2])


def test_factor_levels_follow_textbook_order():
    assert factor_levels(2) == [[-1, -1], [1, -1], [-1, 1], [1, 1]]


def test_cochran_critical_value_matches_table():
    assert cochran_critical(8, 1) == pytest.approx(0.6798, abs=5e-4)
    assert cochran_critical(4, 2) == pytest.approx(0.7679, abs=5e-4)


def test_natural_coefficients_reproduce_normalized_equation():
    coefficients = [5.0, 1.0, -2.0, 0.5]
    terms = [(), (0,), (1,), (0, 1)]
    centers, halves = [4.0, 0.5], [0.2, 0.1]
    natural = natural_coefficients(coefficients, terms, centers, halves)
    x1, x2 = 4.1, 0.45
    n1, n2 = (x1 - 4.0) / 0.2, (x2 - 0.5) / 0.1
    normalized = 5.0 + n1 - 2.0 * n2 + 0.5 * n1 * n2
    value = (
        natural[()]
        + natural[(0,)] * x1
        + natural[(1,)] * x2
        + natural[(0, 1)] * x1 * x2
    )
    assert value == pytest.approx(normalized)


def test_full_factorial_requires_power_of_two():
    with pytest.raises(ValueError):
        full_factorial([[1, 2], [2, 3], [3, 4]])


def test_student_and_fisher_values():
    """Критичні значення та t-статистики для плану з p = 2 і D = 2."""
    table = {
        (-1, -1, 1): 8, (-1, 1, -1): 32, (1, -1, -1): 16, (1, 1, 1): 24,
        (-1, -1, -1): 8, (-1, 1, 1): 24, (1, -1, 1): 16, (1, 1, -1): 48,
    }  # fmt: skip
    observations = [
        [table[tuple(levels)] - 1, table[tuple(levels)] + 1]
        for levels in factor_levels(3)
    ]
    result = full_factorial(observations)
    assert result.reproducibility == pytest.approx(2.0)
    assert result.coefficient_std == pytest.approx(0.5**1.5)  # √(2 / (8·2))
    assert result.student_critical == pytest.approx(2.306, abs=1e-3)
    assert result.student_t[1] == pytest.approx(4 / 0.5**1.5)
    assert result.significant == [True, True, True, True, False, True, True, True]
    assert result.adequate is True


def test_adequacy_is_untestable_when_all_terms_significant():
    levels = [0, 3, 5, 9, 14, 20, 27, 35]
    observations = [
        [10 + j + 0.01 * k, 10 + j - 0.01 * k] for k, j in enumerate(levels)
    ]
    result = full_factorial(observations)
    assert all(result.significant)
    assert result.adequate is None


def test_cochran_and_welch_on_unequal_variances():
    narrow = [10.0, 10.1, 9.9, 10.05, 9.95, 10.02]
    wide = [9.0, 11.0, 8.5, 11.5, 10.0, 10.5]
    homogeneity = cochran_test([narrow, wide])
    assert not homogeneity.homogeneous
    welch = welch_anova([narrow, wide])
    assert not welch.significant
    pairs = pairwise_welch(
        {"a": narrow, "b": wide, "c": [12.0, 12.1, 11.9, 12.0, 12.1, 11.9]}
    )
    assert pairs["a", "b"].alpha == pytest.approx(0.05 / 3)
    assert not pairs["a", "b"].significant
    assert pairs["a", "c"].significant
