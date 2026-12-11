"""Mortality tables, survival functions and longevity shocks.

A :class:`MortalityTable` holds annual death probabilities ``q_x`` for integer ages
``min_age..omega`` with ``q_omega = 1``. Survival at fractional ages uses, by default, the
uniform distribution of deaths (UDD) assumption: ``l_x`` is linear between integer ages, so
``_t p_x = 1 - t q_x`` for integer ``x`` and ``0 <= t <= 1``. The constant force of mortality
assumption (``_t p_x = p_x ** t``) is available as an alternative.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pandas as pd

from rentas.config import ROOT

RV08_PATH = ROOT / "data" / "raw" / "tabla_mortalidad_rentistas_rv08.csv"
# CSV suffixes are Spanish (h = hombres, m = mujeres); code uses M = male, F = female.
RV08_SEX_COLUMNS = {"M": "h", "F": "m"}
SEXES = ("M", "F")
FRACTIONAL_ASSUMPTIONS = ("udd", "constant_force")

ArrayLike = npt.ArrayLike
FloatArray = npt.NDArray[np.float64]


@dataclass(frozen=True)
class MortalityTable:
    """Annual mortality rates for one sex, ages ``min_age`` to ``omega``.

    Attributes:
        name: Table identifier, e.g. ``"RV08"``.
        sex: ``"M"`` or ``"F"``.
        min_age: First age in the table.
        qx: Death probabilities for ages ``min_age..omega``; the last value must be 1.
        shock: Longevity shock already applied (fraction by which ``q_x`` was reduced).
        fractional: Survival between integer ages, ``"udd"`` or ``"constant_force"``.
    """

    name: str
    sex: str
    min_age: int
    qx: FloatArray
    shock: float = 0.0
    fractional: str = "udd"
    _lx: FloatArray = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        qx = np.asarray(self.qx, dtype=float)
        if qx.ndim != 1 or qx.size < 2:
            raise ValueError("qx must be a 1-D array with at least two ages")
        if np.any((qx < 0) | (qx > 1)) or np.any(~np.isfinite(qx)):
            raise ValueError("qx must lie in [0, 1]")
        if qx[-1] != 1.0:
            raise ValueError("The table must close with q_omega = 1")
        if self.sex not in SEXES:
            raise ValueError(f"sex must be one of {SEXES}")
        if self.fractional not in FRACTIONAL_ASSUMPTIONS:
            raise ValueError(f"fractional must be one of {FRACTIONAL_ASSUMPTIONS}")
        qx.setflags(write=False)
        object.__setattr__(self, "qx", qx)
        # l_x for ages min_age..omega+1 with radix 1; l_{omega+1} = 0.
        lx = np.concatenate([[1.0], np.cumprod(1.0 - qx)])
        lx[-1] = 0.0
        lx.setflags(write=False)
        object.__setattr__(self, "_lx", lx)

    @property
    def omega(self) -> int:
        """Last age with a positive number of survivors."""
        return self.min_age + self.qx.size - 1

    @property
    def ages(self) -> npt.NDArray[np.int64]:
        return np.arange(self.min_age, self.omega + 1)

    @property
    def px(self) -> FloatArray:
        """One-year survival probabilities ``p_x = 1 - q_x``."""
        return 1.0 - self.qx

    def lx(self, radix: float = 1.0) -> FloatArray:
        """Survivors at integer ages ``min_age..omega+1`` (the last entry is 0)."""
        return radix * self._lx

    def survivors(self, x: ArrayLike) -> FloatArray:
        """Survivors (radix 1 at ``min_age``) at real ages.

        Between integer ages ``n`` and ``n + 1``, with ``t = x - n``: ``l_n (1 - t q_n)`` under
        UDD and ``l_n p_n ** t`` under constant force. Zero from age ``omega + 1`` on.
        """
        x = np.asarray(x, dtype=float)
        if np.any(x < self.min_age):
            raise ValueError(f"Age below the table's minimum age {self.min_age}")
        idx = np.floor(x).astype(np.int64) - self.min_age
        inside = idx <= self.qx.size - 1
        i = np.where(inside, idx, 0)
        t = x - np.floor(x)
        if self.fractional == "udd":
            within = 1.0 - t * self.qx[i]
        else:
            with np.errstate(divide="ignore"):
                within = np.where(t > 0, self.px[i] ** t, 1.0)
        return np.where(inside, self._lx[i] * within, 0.0)

    def tpx(self, x: ArrayLike, t: ArrayLike) -> FloatArray:
        """Probability that a life aged ``x`` survives ``t`` more years (UDD for fractions)."""
        x = np.asarray(x, dtype=float)
        lx = self.survivors(x)
        with np.errstate(divide="ignore", invalid="ignore"):
            out = np.where(lx > 0, self.survivors(x + np.asarray(t, dtype=float)) / lx, 0.0)
        return out

    def monthly_survival(self, x: float, n_months: int | None = None) -> FloatArray:
        """Survival probabilities ``_{k/12} p_x`` for ``k = 0..n_months``.

        By default the horizon runs until age ``omega + 1``, where survival reaches zero.
        """
        if n_months is None:
            n_months = int(np.ceil((self.omega + 1 - x) * 12))
        k = np.arange(n_months + 1)
        return self.tpx(x, k / 12.0)

    def shocked(self, s: float) -> MortalityTable:
        """Return the table with ``q_x * (1 - s)`` for every age below ``omega``.

        ``s > 0`` is a longevity shock (lower mortality); ``s < 0`` raises mortality,
        capped at 1. ``q_omega`` stays at 1 so the table still closes. Shocks compound
        multiplicatively with any shock already applied.
        """
        if not np.isfinite(s) or s > 1:
            raise ValueError("Shock must be a finite fraction no greater than 1")
        qx = np.minimum(self.qx * (1.0 - s), 1.0)
        qx[-1] = 1.0
        combined = 1.0 - (1.0 - self.shock) * (1.0 - s)
        return MortalityTable(
            self.name, self.sex, self.min_age, qx, shock=combined, fractional=self.fractional
        )

    def with_fractional(self, fractional: str) -> MortalityTable:
        """Same rates with a different assumption between integer ages."""
        return MortalityTable(
            self.name, self.sex, self.min_age, self.qx, shock=self.shock, fractional=fractional
        )

    def curtate_life_expectancy(self, x: float) -> float:
        """``e_x = sum_{k>=1} _k p_x``: expected number of whole years lived after ``x``."""
        k = np.arange(1, self.omega + 2 - int(np.floor(x)) + 1)
        return float(self.tpx(x, k).sum())

    def complete_life_expectancy(self, x: float) -> float:
        """``e°_x`` under UDD: integrates the piecewise-linear ``l`` exactly (trapezoids)."""
        if self.fractional != "udd":
            raise NotImplementedError("Closed-form e°_x is implemented for UDD only")
        start = float(x)
        breaks = np.arange(np.floor(start) + 1, self.omega + 2, dtype=float)
        grid = np.concatenate([[start], breaks[breaks > start]])
        l_grid = self.survivors(grid)
        area = np.sum((l_grid[:-1] + l_grid[1:]) / 2.0 * np.diff(grid))
        return float(area / self.survivors(start))

    def to_frame(self) -> pd.DataFrame:
        """Life table as a DataFrame with ``age, qx, px, lx, dx`` (radix 1)."""
        lx = self._lx[:-1]
        return pd.DataFrame(
            {
                "age": self.ages,
                "qx": self.qx,
                "px": self.px,
                "lx": lx,
                "dx": lx * self.qx,
            }
        )


def load_rv08(path: Path = RV08_PATH) -> dict[str, MortalityTable]:
    """Load the RV08 annuitant tables (Superfinanciera, Resolución 1555 de 2010).

    Returns a mapping ``{"M": table_men, "F": table_women}``.
    """
    raw = pd.read_csv(path).sort_values("edad")
    ages = raw["edad"].to_numpy()
    if not np.array_equal(ages, np.arange(ages[0], ages[-1] + 1)):
        raise ValueError("RV08 ages must be consecutive")
    return {
        sex: MortalityTable("RV08", sex, int(ages[0]), raw[f"qx_{suffix}"].to_numpy(dtype=float))
        for sex, suffix in RV08_SEX_COLUMNS.items()
    }


def tables_to_frame(tables: dict[str, MortalityTable]) -> pd.DataFrame:
    """Long-format frame ``table_name, sex, age, qx, lx`` ready to load into DuckDB."""
    frames = [
        t.to_frame()[["age", "qx", "lx"]].assign(table_name=t.name, sex=sex)
        for sex, t in tables.items()
    ]
    return pd.concat(frames, ignore_index=True)[["table_name", "sex", "age", "qx", "lx"]]
