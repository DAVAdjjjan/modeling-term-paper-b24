"""Закони розподілу затримок: параметри та середні значення вибірок."""

import math
import statistics
from random import Random

import pytest

from petri.distributions import Constant, Erlang, Exponential, Normal, Uniform


@pytest.mark.parametrize(
    "delay",
    [Exponential(2.0), Uniform(1.0, 5.0), Normal(6.0, 1.0), Erlang(3.0, 4)],
    ids=str,
)
def test_sample_mean_matches_declared_mean(delay):
    rng = Random(1)
    sample = [delay.sample(rng) for _ in range(20_000)]
    assert min(sample) >= 0
    assert statistics.fmean(sample) == pytest.approx(delay.mean, rel=0.03)


def test_erlang_variance_depends_on_order():
    rng = Random(2)
    sample = [Erlang(3.0, 4).sample(rng) for _ in range(20_000)]
    assert statistics.variance(sample) == pytest.approx(3.0**2 / 4, rel=0.05)


@pytest.mark.parametrize(
    "create",
    [
        lambda: Constant(-1),
        lambda: Constant(math.nan),
        lambda: Exponential(0),
        lambda: Exponential(math.inf),
        lambda: Uniform(3, 1),
        lambda: Normal(1, 0),
        lambda: Erlang(1.0, 1.5),
    ],
)
def test_invalid_parameters_are_rejected(create):
    with pytest.raises(ValueError):
        create()
