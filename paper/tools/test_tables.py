"""Допоміжні функції, що формують числа й речення записки."""

import pytest

from tools.tables import (
    correlation_index,
    integer,
    p_value,
    predict,
    times,
    values_word,
)


@pytest.mark.parametrize(
    ("count", "text"),
    [(1, "1~раз"), (21, "21~раз"), (3, "3~рази"), (22, "22~рази"), (12, "12~разів"),
     (180, "180~разів")],
)  # fmt: skip
def test_times_agrees_with_numeral(count, text):
    assert times(count) == text


def test_values_word():
    assert values_word(14) == "теоретичних значень"
    assert values_word(21) == "теоретичне значення"
    assert values_word(3) == "теоретичні значення"


def test_integer_groups_large_numbers():
    assert integer(9999) == "9999"
    assert integer(22300) == "22\\,300"
    assert integer(1257746) == "1\\,257\\,746"


def test_p_value_format():
    assert p_value(0.2) == "0,200"
    assert p_value(3e-31) == "$3 \\cdot 10^{-31}$"
    assert p_value(0.00096) == "$1 \\cdot 10^{-3}$"


ANALYSIS = {
    "coefficients": [10.0, 2.0, 0.5, -1.0, 0.0, 0.0, 0.0, 0.0],
    "terms": [[], [0], [1], [2], [0, 1], [0, 2], [1, 2], [0, 1, 2]],
    "significant": [True, True, False, True, False, False, False, False],
}


def test_predict_uses_only_significant_terms():
    assert predict(ANALYSIS, [1, 1, 1]) == pytest.approx(10 + 2 - 1)


def test_correlation_index_is_one_without_noise():
    levels = [[-1, -1, -1], [1, -1, -1], [-1, 1, -1], [1, 1, -1],
              [-1, -1, 1], [1, -1, 1], [-1, 1, 1], [1, 1, 1]]  # fmt: skip
    observations = [[predict(ANALYSIS, x)] * 2 for x in levels]
    data = {"analysis": ANALYSIS, "levels": levels, "observations": observations}
    assert correlation_index(data) == pytest.approx(1.0)
