import math

import pytest

from petri.accumulators import TimeWeighted
from qnet import estimate


def test_time_weighted_mean():
    value = TimeWeighted()
    value.update(1.0, 2.0)  # 0 на [0; 1), 2 на [1; 3)
    value.update(3.0, 0.0)
    assert value.mean(4.0) == pytest.approx(1.0)
    assert value.peak(4.0) == 2.0


def test_reset_keeps_current_value():
    value = TimeWeighted()
    value.update(1.0, 3.0)
    value.reset(2.0)
    assert value.mean(4.0) == pytest.approx(3.0)


def test_estimate_confidence_interval():
    result = estimate([1.0, 2.0, 3.0, 4.0])
    assert result.mean == 2.5
    assert result.half_width == pytest.approx(3.182446 * 1.290994 / 2, rel=1e-5)
    assert result.covers(2.5)
    assert math.isnan(estimate([1.0]).half_width)


def test_peak_ignores_values_that_did_not_last():
    value = TimeWeighted(5.0)
    value.update(0.0, 2.0)
    value.update(1.0, 9.0)
    value.update(1.0, 1.0)
    assert value.peak(1.0) == 2.0
    value.update(3.0, 4.0)
    assert value.peak(3.0) == 2.0
    assert value.peak(3.5) == 4.0
    value.reset(4.0)
    assert value.peak(5.0) == 4.0
