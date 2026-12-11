"""Tests for rentas.annuities against closed-form and hand-computed cases."""

from __future__ import annotations

import numpy as np
import pytest

from rentas.annuities import (
    PAYMENTS_PER_YEAR,
    annuity_factor,
    growth_factors,
    joint_annuity_factor,
    payment_schedule,
    pv_by_adjustment_year,
    survival_single,
    value_with_growth,
)
from rentas.mortality import MortalityTable, load_rv08


@pytest.fixture(scope="module")
def rv08() -> dict[str, MortalityTable]:
    return load_rv08()


def constant_q_table(q: float, years: int = 700, fractional: str = "udd") -> MortalityTable:
    """Synthetic test table with the same q at every age, closed with q = 1 at the end."""
    qx = np.full(years, q)
    qx[-1] = 1.0
    return MortalityTable("test", "M", 0, qx, fractional=fractional)


# Weights for months January..December when the valuation starts in January.
WEIGHTS_FROM_JANUARY = np.array([1.0] * 11 + [2.0])


# --- Payment schedule -------------------------------------------------------------------


def test_thirteen_payments_per_year() -> None:
    sched = payment_schedule(36, start_month=5)
    assert sched.weights.sum() == 3 * PAYMENTS_PER_YEAR


def test_schedule_without_extra_payment() -> None:
    assert payment_schedule(24, extra_december=False).weights.sum() == 24


def test_adjustment_years_change_in_january() -> None:
    sched = payment_schedule(15, start_month=11)
    # Nov, Dec at level 0; Jan..Dec at level 1; Jan of the following year at level 2.
    assert sched.adjustment_year.tolist() == [0, 0] + [1] * 12 + [2]
    assert sched.weights[1] == 2.0  # December
    assert sched.weights[13] == 2.0


@pytest.mark.parametrize(("n", "start"), [(0, 1), (12, 0), (12, 13)])
def test_schedule_rejects_bad_input(n: int, start: int) -> None:
    with pytest.raises(ValueError):
        payment_schedule(n, start_month=start)


# --- Closed forms -----------------------------------------------------------------------


@pytest.mark.parametrize(("mu", "rate", "growth"), [(0.05, 0.04, 0.0), (0.1, 0.03, 0.02)])
def test_constant_force_closed_form(mu: float, rate: float, growth: float) -> None:
    """With constant force mu, _{k/12}p = exp(-mu k/12): a geometric series per year.

    a = sum_m w_m r^m / (1 - r^12 (1 + g)), with r = (v e^-mu)^(1/12).
    """
    table = constant_q_table(1.0 - np.exp(-mu), fractional="constant_force")
    r = ((1.0 + rate) ** -1 * np.exp(-mu)) ** (1.0 / 12.0)
    m = np.arange(12)
    expected = (WEIGHTS_FROM_JANUARY * r**m).sum() / (1.0 - r**12 * (1.0 + growth))
    got = annuity_factor(table, 30, rate, growth=growth, start_month=1)
    assert got == pytest.approx(expected, rel=1e-10)


def test_udd_constant_q_closed_form() -> None:
    """Under UDD with constant q: _{12n+m}p = p^n (1 - m q / 12).

    a = sum_m w_m v^(m/12) (1 - m q / 12) / (1 - v p).
    """
    q, rate = 0.06, 0.05
    table = constant_q_table(q)
    v = 1.0 / (1.0 + rate)
    m = np.arange(12)
    expected = (WEIGHTS_FROM_JANUARY * v ** (m / 12) * (1 - m * q / 12)).sum() / (1 - v * (1 - q))
    assert annuity_factor(table, 10, rate, start_month=1) == pytest.approx(expected, rel=1e-10)


@pytest.mark.parametrize("sex", ["M", "F"])
@pytest.mark.parametrize("x", [20, 65, 90])
def test_zero_rate_equals_expected_number_of_payments(
    rv08: dict[str, MortalityTable], sex: str, x: int
) -> None:
    """At 0 % the factor counts expected payments.

    Under UDD and integer age, monthly survival summed is 12 e°_x + 1/2 (trapezoid rule is
    exact for a piecewise-linear l). The extra December mesada adds the survival at each
    December: months 11, 23, ... when the valuation starts in January.
    """
    t = rv08[sex]
    twelve = annuity_factor(t, x, 0.0, extra_december=False)
    assert twelve == pytest.approx(12 * t.complete_life_expectancy(x) + 0.5, rel=1e-12)

    n_years = t.omega + 1 - x
    decembers = t.tpx(x, (12 * np.arange(n_years) + 11) / 12).sum()
    assert annuity_factor(t, x, 0.0, start_month=1) == pytest.approx(twelve + decembers)


# --- Hand-computed cases ----------------------------------------------------------------

# One-year table: everyone aged 110 dies within the year (q_110 = 1).
LAST_YEAR = MortalityTable("hand", "F", 109, np.array([0.6, 1.0]))


def test_hand_single_life() -> None:
    """Life aged 110, valuation at the start of December.

    Survival at month k is 1 - k/12 (UDD). k = 0 is December: 2 mesadas, certain.
    k = 1..11 are January..November after one adjustment.
      rate 0, growth 0:   2 + sum_{k=1}^{11} (1 - k/12) = 2 + 11 - 66/12 = 7.5
      rate 0, growth 10 %: 2 + 5.5 * 1.1 = 8.05
    """
    assert annuity_factor(LAST_YEAR, 110, 0.0, start_month=12) == pytest.approx(7.5)
    assert annuity_factor(LAST_YEAR, 110, 0.0, growth=0.10, start_month=12) == pytest.approx(8.05)


def test_hand_single_life_with_discount() -> None:
    """Same case at 10 %: 2 + sum_{k=1}^{11} (1 - k/12) 1.1^(-k/12)."""
    terms = [(1 - k / 12) * 1.1 ** (-k / 12) for k in range(1, 12)]
    assert annuity_factor(LAST_YEAR, 110, 0.10, start_month=12) == pytest.approx(2 + sum(terms))


def test_hand_joint_life() -> None:
    """Two lives aged 110: s = 1 - k/12 each, P(at least one alive) = 2s - s^2.

    rate 0: 2 + sum_{k=1}^{11} (2 s_k - s_k^2) = 2 + 11 - (1^2 + ... + 11^2)/144
          = 13 - 506/144 = 9.486111...
    """
    got = joint_annuity_factor(LAST_YEAR, 110, LAST_YEAR, 110, 0.0, start_month=12)
    assert got == pytest.approx(13 - 506 / 144)


def test_hand_two_year_table() -> None:
    """Life aged 109 (q = 0.6) valued in January at 0 %, 12 mesadas a year.

    Months 0..12: 1 - 0.05 k; months 12..24: 0.4 (1 - (k - 12)/12).
    Sum over k = 0..23: [12 - 0.05 * 66] + 0.4 [12 - 66/12] = 8.7 + 2.6 = 11.3
    """
    got = annuity_factor(LAST_YEAR, 109, 0.0, start_month=1, extra_december=False)
    assert got == pytest.approx(11.3)


# --- Joint life properties --------------------------------------------------------------


def test_joint_exceeds_each_single(rv08: dict[str, MortalityTable]) -> None:
    m, f = rv08["M"], rv08["F"]
    joint = joint_annuity_factor(m, 65, f, 60, 0.04)
    assert joint > annuity_factor(m, 65, 0.04)
    assert joint > annuity_factor(f, 60, 0.04)


def test_joint_identity(rv08: dict[str, MortalityTable]) -> None:
    """a_{x̄y} = a_x + a_y - a_xy, with a_xy the joint-life (first death) annuity."""
    m, f, rate = rv08["M"], rv08["F"], 0.04
    n = 12 * (m.omega + 1 - 50)
    joint_first = survival_single(m, 70, n) * survival_single(f, 50, n)
    a_xy = value_with_growth(pv_by_adjustment_year(joint_first, rate))
    expected = annuity_factor(m, 70, rate) + annuity_factor(f, 50, rate) - a_xy
    assert joint_annuity_factor(m, 70, f, 50, rate) == pytest.approx(expected)


def test_joint_is_symmetric(rv08: dict[str, MortalityTable]) -> None:
    m, f = rv08["M"], rv08["F"]
    assert joint_annuity_factor(m, 70, f, 66, 0.04) == pytest.approx(
        joint_annuity_factor(f, 66, m, 70, 0.04)
    )


# --- Rates, growth and shocks -----------------------------------------------------------


def test_factor_decreases_with_rate(rv08: dict[str, MortalityTable]) -> None:
    values = [annuity_factor(rv08["M"], 65, r) for r in (0.0, 0.02, 0.04, 0.06)]
    assert all(np.diff(values) < 0)


def test_factor_increases_with_growth(rv08: dict[str, MortalityTable]) -> None:
    base = annuity_factor(rv08["F"], 62, 0.04)
    assert annuity_factor(rv08["F"], 62, 0.04, growth=0.01) > base
    assert annuity_factor(rv08["F"], 62, 0.04, growth=-0.01) < base


def test_longevity_shock_increases_factor(rv08: dict[str, MortalityTable]) -> None:
    t = rv08["M"]
    assert annuity_factor(t.shocked(0.2), 65, 0.04) > annuity_factor(t, 65, 0.04)


def test_pv_by_year_sums_to_factor(rv08: dict[str, MortalityTable]) -> None:
    t = rv08["M"]
    surv = survival_single(t, 65, 12 * (t.omega + 1 - 65))
    pv = pv_by_adjustment_year(surv, 0.04, start_month=7)
    assert pv.sum() == pytest.approx(annuity_factor(t, 65, 0.04, start_month=7))


def test_growth_factors_scalar_vs_array() -> None:
    np.testing.assert_allclose(growth_factors(0.03, 5), growth_factors([0.03] * 4, 5))
    np.testing.assert_allclose(growth_factors(0.03, 5), 1.03 ** np.arange(5))


def test_growth_factors_pads_last_rate() -> None:
    np.testing.assert_allclose(growth_factors([0.1, 0.0], 4), [1.0, 1.1, 1.1, 1.1])


def test_growth_paths_are_vectorized(rv08: dict[str, MortalityTable]) -> None:
    t = rv08["M"]
    surv = survival_single(t, 65, 12 * (t.omega + 1 - 65))
    pv = pv_by_adjustment_year(surv, 0.04)
    paths = np.array([[0.0] * 50, [0.01] * 50, [0.02] * 50])
    values = value_with_growth(pv, paths)
    assert values.shape == (3,)
    for g, v in zip((0.0, 0.01, 0.02), values, strict=False):
        assert v == pytest.approx(annuity_factor(t, 65, 0.04, growth=g))


def test_invalid_rate_rejected(rv08: dict[str, MortalityTable]) -> None:
    with pytest.raises(ValueError):
        annuity_factor(rv08["M"], 65, -1.0)
