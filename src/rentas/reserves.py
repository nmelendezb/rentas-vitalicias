"""Mathematical reserve per policy and in aggregate.

The reserve of a policy is the expected present value of its future mesadas. Everything is
built on one matrix: for each policy, the present value (at zero growth, per unit of monthly
pension) of the expected payments of each adjustment year (see
:func:`rentas.annuities.pv_by_adjustment_year`). The base reserve is the row sum times the
pension; indexation scenarios (``rentas.indexation``) reweight the columns.

Status of a policy:
* no spouse: single-life annuity on the annuitant;
* spouse: last-survivor annuity (100 % substitution), lives independent.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd

from rentas.annuities import (
    pv_by_adjustment_year,
    survival_joint_last,
    survival_single,
)
from rentas.mortality import MortalityTable

FloatArray = npt.NDArray[np.float64]


@dataclass(frozen=True)
class PolicyPV:
    """Per-policy present value by adjustment year.

    Attributes:
        policy_id: Policy identifiers, aligned with the rows of ``pv``.
        pv: Array ``(n_policies, n_years)``; ``pv[i, j]`` is the discounted expected number of
            mesadas policy ``i`` pays after ``j`` January adjustments (no growth applied).
        rate: Discount rate used.
    """

    policy_id: npt.NDArray[np.int64]
    pv: FloatArray
    rate: float

    @property
    def annuity_factor(self) -> FloatArray:
        """Annuity factor per policy at zero growth (row sums)."""
        return self.pv.sum(axis=1)

    @property
    def n_years(self) -> int:
        return self.pv.shape[1]


def _policy_key(row: pd.Series) -> tuple:
    if bool(row["has_spouse"]):
        return (row["sex"], int(row["age"]), row["spouse_sex"], int(row["spouse_age"]))
    return (row["sex"], int(row["age"]), None, None)


def policy_pv_matrix(
    portfolio: pd.DataFrame,
    tables: dict[str, MortalityTable],
    rate: float,
    start_month: int = 1,
) -> PolicyPV:
    """Build the :class:`PolicyPV` for a portfolio.

    Policies with the same (sex, age, spouse sex, spouse age) share their row, so each
    distinct status is computed once.
    """
    keys = [_policy_key(row) for _, row in portfolio.iterrows()]
    cache: dict[tuple, FloatArray] = {}
    for key in dict.fromkeys(keys):
        sex, age, spouse_sex, spouse_age = key
        t = tables[sex]
        n = int(np.ceil((t.omega + 1 - age) * 12))
        if spouse_sex is None:
            surv = survival_single(t, age, n)
        else:
            ts = tables[spouse_sex]
            n = max(n, int(np.ceil((ts.omega + 1 - spouse_age) * 12)))
            surv = survival_joint_last(t, age, ts, spouse_age, n)
        cache[key] = pv_by_adjustment_year(surv, rate, start_month=start_month)

    n_years = max(v.size for v in cache.values())
    pv = np.zeros((len(keys), n_years))
    for i, key in enumerate(keys):
        row = cache[key]
        pv[i, : row.size] = row
    return PolicyPV(portfolio["policy_id"].to_numpy(), pv, rate)


def base_reserves(portfolio: pd.DataFrame, ppv: PolicyPV, scenario: str = "base") -> pd.DataFrame:
    """Reserve per policy with constant real mesadas (no growth over inflation).

    Returns ``scenario, policy_id, annuity_factor, reserve_cop``.
    """
    if not np.array_equal(portfolio["policy_id"].to_numpy(), ppv.policy_id):
        raise ValueError("Portfolio and PV matrix are not aligned")
    factor = ppv.annuity_factor
    return pd.DataFrame(
        {
            "scenario": scenario,
            "policy_id": ppv.policy_id,
            "annuity_factor": factor,
            "reserve_cop": portfolio["pension_cop"].to_numpy() * factor,
        }
    )


def total_reserve(reserves: pd.DataFrame) -> float:
    """Aggregate reserve: sum of the individual reserves."""
    return float(reserves["reserve_cop"].sum())
