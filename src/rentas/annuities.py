"""Present value of monthly life annuities with 13 payments a year.

Payment convention (Colombian pension system):

* One *mesada* is paid at the start of every month (annuity-due), the first one at the
  valuation date, which falls at the start of month ``start_month``.
* An additional *mesada* is paid together with the December one (Ley 100 de 1993, art. 50),
  so a year has 13 payments.
* Pensions are adjusted once a year, in January. Payments made before the first January
  after the valuation date are at the current level; each later January applies one more
  year of growth. Growth enters as a rate per adjustment year, so indexation scenarios
  (deterministic or simulated) only need the present value of the flows of each
  adjustment year: see :func:`pv_by_adjustment_year`.

Amounts are per unit of monthly pension. Discounting uses an annual effective rate
``rate``: real if flows are in real terms, nominal otherwise.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from rentas.mortality import MortalityTable

FloatArray = npt.NDArray[np.float64]
PAYMENTS_PER_YEAR = 13


@dataclass(frozen=True)
class Schedule:
    """Calendar of monthly payment dates measured in months from the valuation date.

    Attributes:
        months: ``k = 0..n-1``; payment ``k`` happens ``k / 12`` years after valuation.
        weights: Number of mesadas paid at each date (2 in December with the extra payment).
        adjustment_year: How many January adjustments have occurred by payment ``k``.
    """

    months: npt.NDArray[np.int64]
    weights: FloatArray
    adjustment_year: npt.NDArray[np.int64]

    @property
    def times(self) -> FloatArray:
        return self.months / 12.0


def payment_schedule(n_months: int, start_month: int = 1, extra_december: bool = True) -> Schedule:
    """Build the payment calendar for ``n_months`` monthly dates starting in ``start_month``."""
    if not 1 <= start_month <= 12:
        raise ValueError("start_month must be between 1 and 12")
    if n_months < 1:
        raise ValueError("n_months must be positive")
    k = np.arange(n_months)
    shifted = start_month - 1 + k
    calendar_month = shifted % 12 + 1
    weights = np.ones(n_months)
    if extra_december:
        weights[calendar_month == 12] += 1.0
    return Schedule(months=k, weights=weights, adjustment_year=shifted // 12)


def _horizon_months(*tables_and_ages: tuple[MortalityTable, float]) -> int:
    """Months until every life in the group has reached ``omega + 1``."""
    return max(int(np.ceil((t.omega + 1 - x) * 12)) for t, x in tables_and_ages)


def survival_single(table: MortalityTable, x: float, n_months: int) -> FloatArray:
    """``_{k/12} p_x`` for ``k = 0..n_months-1``."""
    return table.tpx(x, np.arange(n_months) / 12.0)


def survival_joint_last(
    table_x: MortalityTable, x: float, table_y: MortalityTable, y: float, n_months: int
) -> FloatArray:
    """Probability that at least one of two independent lives is alive (last-survivor status).

    This is the payment probability of a pension with 100 % substitution to the beneficiary.
    """
    px = survival_single(table_x, x, n_months)
    py = survival_single(table_y, y, n_months)
    return px + py - px * py


def _discount(rate: float, times: FloatArray) -> FloatArray:
    if rate <= -1:
        raise ValueError("rate must be greater than -100 %")
    return (1.0 + rate) ** (-times)


def _expected_pv(
    survival: FloatArray, rate: float, start_month: int, extra_december: bool
) -> tuple[FloatArray, Schedule]:
    sched = payment_schedule(survival.size, start_month, extra_december)
    return survival * sched.weights * _discount(rate, sched.times), sched


def pv_by_adjustment_year(
    survival: FloatArray, rate: float, start_month: int = 1, extra_december: bool = True
) -> FloatArray:
    """Present value at 0 % growth of the expected payments of each adjustment year.

    Entry ``j`` sums the discounted expected payments made after ``j`` January adjustments.
    With growth rates ``g_1, g_2, ...`` per adjustment, the annuity value is
    ``pv[0] + sum_j pv[j] * prod_{l<=j} (1 + g_l)``.
    """
    pv, sched = _expected_pv(survival, rate, start_month, extra_december)
    return np.bincount(sched.adjustment_year, weights=pv)


def growth_factors(growth: float | npt.ArrayLike, n_years: int) -> FloatArray:
    """Cumulative growth ``prod_{l<=j} (1 + g_l)`` for ``j = 0..n_years-1`` (``j = 0`` is 1).

    ``growth`` is a scalar (constant rate) or an array whose last axis holds the rates of
    adjustments ``1..n_years-1``. Leading axes (e.g. simulated paths) are kept. If fewer
    rates are given than needed, the last one is repeated.
    """
    g = np.asarray(growth, dtype=float)
    if g.ndim == 0:
        g = np.full(max(n_years - 1, 0), float(g))
    needed = max(n_years - 1, 0)
    if g.shape[-1] < needed:
        pad = np.repeat(g[..., -1:], needed - g.shape[-1], axis=-1)
        g = np.concatenate([g, pad], axis=-1)
    g = g[..., :needed]
    ones = np.ones((*g.shape[:-1], 1))
    return np.concatenate([ones, np.cumprod(1.0 + g, axis=-1)], axis=-1)


def value_with_growth(pv_years: FloatArray, growth: float | npt.ArrayLike = 0.0) -> FloatArray:
    """Annuity value from :func:`pv_by_adjustment_year` and growth rates per adjustment."""
    return growth_factors(growth, pv_years.shape[-1]) @ pv_years


def annuity_factor(
    table: MortalityTable,
    x: float,
    rate: float,
    growth: float | npt.ArrayLike = 0.0,
    start_month: int = 1,
    extra_december: bool = True,
) -> float:
    """Expected present value of 1 per month for life, paid monthly in advance.

    With ``extra_december=True`` (default) the annuitant receives 13 mesadas a year.
    """
    surv = survival_single(table, x, _horizon_months((table, x)))
    return float(
        value_with_growth(pv_by_adjustment_year(surv, rate, start_month, extra_december), growth)
    )


def joint_annuity_factor(
    table_x: MortalityTable,
    x: float,
    table_y: MortalityTable,
    y: float,
    rate: float,
    growth: float | npt.ArrayLike = 0.0,
    start_month: int = 1,
    extra_december: bool = True,
) -> float:
    """Annuity paid while the annuitant ``x`` or the beneficiary ``y`` is alive.

    Models a pension with 100 % substitution to a spouse: the same mesada continues after
    the first death. Lives are assumed independent.
    """
    n = _horizon_months((table_x, x), (table_y, y))
    surv = survival_joint_last(table_x, x, table_y, y, n)
    return float(
        value_with_growth(pv_by_adjustment_year(surv, rate, start_month, extra_december), growth)
    )
