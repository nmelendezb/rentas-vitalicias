"""Risk measures on simulated losses (VaR, TVaR, capital-style measure) and sensitivities.

The capital measure, VaR at 99.5 % minus the mean, is *inspired by* Solvency II (EU). It is
not the Colombian regulatory capital calculation.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd


def value_at_risk(losses: npt.ArrayLike, level: float) -> float:
    """Empirical quantile of the loss distribution at ``level`` (losses are positive)."""
    x = np.asarray(losses, dtype=float)
    if not 0 < level < 1:
        raise ValueError("level must be in (0, 1)")
    return float(np.quantile(x, level, method="higher"))


def tail_value_at_risk(losses: npt.ArrayLike, level: float) -> float:
    """Mean loss in the worst ``1 - level`` of outcomes (losses at or above the VaR)."""
    x = np.sort(np.asarray(losses, dtype=float))
    # Round first: 1 - 0.995 is 0.005000000000000004 in floating point.
    n_tail = max(1, int(np.ceil(round(x.size * (1 - level), 9))))
    return float(x[-n_tail:].mean())


@dataclass(frozen=True)
class RiskSummary:
    """Distribution summary of the reserve shortfall (simulated PV minus base reserve)."""

    level: float
    n_paths: int
    mean: float
    std: float
    mean_std_error: float
    var: float
    tvar: float
    capital: float  # VaR - mean (Solvency II style, illustrative)
    prob_shortfall: float

    def as_dict(self) -> dict[str, float]:
        return asdict(self)


def summarize(losses: npt.ArrayLike, level: float = 0.995) -> RiskSummary:
    """Mean, VaR, TVaR and capital-style measure of ``losses``."""
    x = np.asarray(losses, dtype=float)
    var = value_at_risk(x, level)
    std = float(x.std(ddof=1))
    return RiskSummary(
        level=level,
        n_paths=int(x.size),
        mean=float(x.mean()),
        std=std,
        mean_std_error=std / np.sqrt(x.size),
        var=var,
        tvar=tail_value_at_risk(x, level),
        capital=var - float(x.mean()),
        prob_shortfall=float((x > 0).mean()),
    )


# --- Sensitivities ----------------------------------------------------------------------


@dataclass(frozen=True)
class Sensitivity:
    """Total reserve when one assumption moves down and up, everything else at base."""

    driver: str
    low_label: str
    high_label: str
    low: float
    high: float
    base: float

    @property
    def low_pct(self) -> float:
        return (self.low / self.base - 1.0) * 100.0

    @property
    def high_pct(self) -> float:
        return (self.high / self.base - 1.0) * 100.0

    @property
    def swing(self) -> float:
        return abs(self.high - self.low)


def sensitivities_frame(items: list[Sensitivity]) -> pd.DataFrame:
    """Tornado table, sorted by swing (largest first)."""
    rows = [
        {
            "driver": s.driver,
            "low_label": s.low_label,
            "high_label": s.high_label,
            "base_cop": s.base,
            "low_cop": s.low,
            "high_cop": s.high,
            "low_pct": s.low_pct,
            "high_pct": s.high_pct,
            "swing_cop": s.swing,
        }
        for s in items
    ]
    return pd.DataFrame(rows).sort_values("swing_cop", ascending=False).reset_index(drop=True)
