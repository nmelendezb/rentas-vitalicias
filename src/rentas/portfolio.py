"""Synthetic (ILLUSTRATIVE) portfolio of life annuities in payment.

The generated portfolio is **ILUSTRATIVO**: it does not describe any insurer's book. Its
parameters live in ``config/assumptions.yaml`` under ``portfolio`` and only aim at a
plausible shape: old-age annuitants, part of them with a spouse beneficiary, and a large
mass of pensions at exactly one minimum wage (1 SMMLV), which is what creates the
indexation risk studied in this project.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any

import numpy as np
import pandas as pd

from rentas.config import ROOT, load_assumptions, value

DATA_LABEL = "ILUSTRATIVO"
WAGE_HISTORY_PATH = ROOT / "data" / "raw" / "salario_minimo_historico.csv"
PORTFOLIO_COLUMNS = [
    "policy_id",
    "sex",
    "age",
    "has_spouse",
    "spouse_sex",
    "spouse_age",
    "pension_smmlv",
    "pension_cop",
    "at_minimum",
    "data_label",
]


@dataclass(frozen=True)
class PortfolioSpec:
    """Parameters of the synthetic portfolio (see ``portfolio`` in the assumptions file)."""

    n_policies: int
    seed: int
    share_male: float
    age_mean_male: float
    age_mean_female: float
    age_sd: float
    age_min: int
    age_max: int
    married_prob_male: float
    married_prob_female: float
    spouse_age_gap_mean: float
    spouse_age_gap_sd: float
    share_minimum_pension: float
    above_minimum_lognormal_mu: float
    above_minimum_lognormal_sigma: float
    max_pension_smmlv: float
    smmlv_reference_year: int
    data_label: str = DATA_LABEL

    def __post_init__(self) -> None:
        for name in ("share_male", "married_prob_male", "married_prob_female"):
            if not 0 <= getattr(self, name) <= 1:
                raise ValueError(f"{name} must be a probability")
        if not 0 <= self.share_minimum_pension <= 1:
            raise ValueError("share_minimum_pension must be a probability")
        if self.n_policies < 1 or self.age_min >= self.age_max or self.max_pension_smmlv <= 1:
            raise ValueError("Inconsistent portfolio size, age range or pension cap")

    @classmethod
    def from_assumptions(
        cls, tree: dict[str, Any] | None = None, **overrides: Any
    ) -> PortfolioSpec:
        """Read every field from ``portfolio.*`` in the assumptions; keyword overrides win."""
        tree = tree or load_assumptions()
        kwargs = {f.name: value(tree, f"portfolio.{f.name}") for f in fields(cls)}
        kwargs.update(overrides)
        return cls(**kwargs)


def reference_smmlv(year: int, path=WAGE_HISTORY_PATH) -> float:
    """Monthly minimum wage in COP for ``year`` from the archived history."""
    wages = pd.read_csv(path).set_index("anio")["smmlv_cop"]
    if year not in wages.index:
        raise KeyError(f"No minimum wage for {year} in {path}")
    return float(wages[year])


def _truncated_normal_int(
    rng: np.random.Generator, mean: np.ndarray, sd: float, low: int, high: int
) -> np.ndarray:
    """Integer ages from a normal distribution truncated to ``[low, high]`` by resampling."""
    out = np.rint(rng.normal(mean, sd)).astype(np.int64)
    bad = (out < low) | (out > high)
    while bad.any():
        out[bad] = np.rint(rng.normal(mean[bad], sd)).astype(np.int64)
        bad = (out < low) | (out > high)
    return out


def generate_portfolio(spec: PortfolioSpec, smmlv_cop: float | None = None) -> pd.DataFrame:
    """Generate the ILLUSTRATIVE portfolio, reproducible for a given ``spec.seed``.

    Columns: ``policy_id, sex, age, has_spouse, spouse_sex, spouse_age, pension_smmlv,
    pension_cop, at_minimum, data_label``. Ages are integer (age at the valuation date).
    Spouses are of the opposite sex. Pensions are multiples of the minimum wage: a share
    ``share_minimum_pension`` is exactly 1 SMMLV, the rest is ``1 + lognormal`` (at least
    1.01), capped at ``max_pension_smmlv``.
    """
    rng = np.random.default_rng(spec.seed)
    n = spec.n_policies
    if smmlv_cop is None:
        smmlv_cop = reference_smmlv(spec.smmlv_reference_year)

    male = rng.random(n) < spec.share_male
    age_mean = np.where(male, spec.age_mean_male, spec.age_mean_female)
    age = _truncated_normal_int(rng, age_mean, spec.age_sd, spec.age_min, spec.age_max)

    married_prob = np.where(male, spec.married_prob_male, spec.married_prob_female)
    has_spouse = rng.random(n) < married_prob
    # Positive gap: the man is older. Spouse age is annuitant age minus gap for men, plus for women.
    gap = rng.normal(spec.spouse_age_gap_mean, spec.spouse_age_gap_sd, n)
    spouse_age_raw = np.rint(np.where(male, age - gap, age + gap)).astype(np.int64)
    spouse_age = np.clip(spouse_age_raw, 18, 105)

    at_minimum = rng.random(n) < spec.share_minimum_pension
    excess = rng.lognormal(spec.above_minimum_lognormal_mu, spec.above_minimum_lognormal_sigma, n)
    above = np.clip(np.round(1.0 + excess, 2), 1.01, spec.max_pension_smmlv)
    pension_smmlv = np.where(at_minimum, 1.0, above)

    df = pd.DataFrame(
        {
            "policy_id": np.arange(1, n + 1),
            "sex": np.where(male, "M", "F"),
            "age": age,
            "has_spouse": has_spouse,
            "spouse_sex": pd.Series(np.where(male, "F", "M")).where(has_spouse),
            "spouse_age": pd.Series(spouse_age).where(has_spouse).astype("Int64"),
            "pension_smmlv": pension_smmlv,
            "pension_cop": np.round(pension_smmlv * smmlv_cop, 0),
            "at_minimum": at_minimum,
            "data_label": spec.data_label,
        }
    )
    return df[PORTFOLIO_COLUMNS]
