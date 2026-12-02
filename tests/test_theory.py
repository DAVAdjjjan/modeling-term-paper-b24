import pytest

from study import theory


def test_mmck_reduces_to_mm1k():
    rho, places = 0.5, 2
    m = theory.mmck(rho, 1.0, 1, places)
    k = places + 1
    p_k = (1 - rho) * rho**k / (1 - rho ** (k + 1))
    assert m.refusal_probability == pytest.approx(p_k)


def test_erlang_b_single_server():
    assert theory.erlang_b(1, 2.0) == pytest.approx(2 / 3)


def test_tandem_without_blocking_matches_mm1k():
    """Якщо друга СМО дуже швидка, блокувань немає і перша СМО — це M/M/1/K."""
    tandem = theory.BlockingTandem(
        0.5, 1.0, 1e4, first_places=2, second_places=1
    ).metrics()
    assert tandem.blocked_probability == pytest.approx(0.0, abs=1e-3)
    expected = theory.mmck(0.5, 1.0, 1, 2).refusal_probability
    assert tandem.refusal_probability == pytest.approx(expected, abs=1e-3)


def test_jackson_rates_with_feedback():
    lam1, lam2 = theory.jackson_rates([1.0, 0.0], [[0.3, 0.7], [0.2, 0.0]])
    assert lam1 == pytest.approx(1 / 0.56)
    assert lam2 == pytest.approx(0.7 / 0.56)


def test_tandem_blocking_probability_grows_with_slow_second_system():
    fast = theory.BlockingTandem(
        0.8, 1.25, 4.0, first_places=1, second_places=0
    ).metrics()
    slow = theory.BlockingTandem(
        0.8, 1.25, 1.0, first_places=1, second_places=0
    ).metrics()
    assert 0 < fast.blocked_probability < slow.blocked_probability
    assert slow.throughput < fast.throughput < 0.8


def test_ordered_overflow_shares_total_load():
    """Три пристрої разом обробляють усе навантаження, крім відмов."""
    loads = theory.ordered_overflow_utilizations(3, 2.0)
    assert loads[0] == pytest.approx(2 / 3)
    assert sum(loads) == pytest.approx(2.0 * (1 - theory.erlang_b(3, 2.0)))
    assert loads == sorted(loads, reverse=True)


def test_mm1_mean_inside():
    assert theory.mm1_mean_inside(0.6, 1.0) == pytest.approx(1.5)
