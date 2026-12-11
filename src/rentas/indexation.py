"""Minimum-wage (SMMLV) versus CPI indexation scenarios, deterministic and stochastic.

Everything is in **real terms** (pesos of the valuation date deflated by the CPI) and in
units of the current minimum wage:

* a pension indexed to the CPI keeps its real value ``m`` (its multiple of today's SMMLV);
* the real minimum wage moves with the spread ``d_t`` between the SMMLV increase and CPI
  inflation: ``S_t = prod_{l<=t} (1 + g_l)``, with ``1 + g = (1 + pi + d) / (1 + pi)``;
* pensions at the minimum follow ``S_t``; and, with the floor (default), any pension pays
  ``max(m, S_t)``, because no pension may fall below one SMMLV.

``S_j`` is indexed by adjustment year ``j`` as in :mod:`rentas.annuities`: ``j = 0`` covers the
payments of the first calendar year after the valuation date, already adjusted once
(January 2027 when valuing at 31 December 2026).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pandas as pd

from rentas.config import ROOT
from rentas.reserves import PolicyPV

FloatArray = npt.NDArray[np.float64]


def real_wage_growth(spread_pp: npt.ArrayLike, cpi: npt.ArrayLike) -> FloatArray:
    """Real growth of the minimum wage given the spread over inflation in percentage points."""
    spread = np.asarray(spread_pp, dtype=float) / 100.0
    cpi = np.asarray(cpi, dtype=float)
    return spread / (1.0 + cpi)


def wage_level_path(real_growth: npt.ArrayLike, n_years: int) -> FloatArray:
    """Real minimum wage ``S_j`` relative to today, for adjustment years ``j = 0..n_years-1``.

    ``real_growth`` is a scalar or an array whose last axis holds the growth of adjustments
    ``1, 2, ...`` (the first one applies to ``j = 0``). Missing years repeat the last rate;
    leading axes (simulated paths) are kept.
    """
    g = np.asarray(real_growth, dtype=float)
    if g.ndim == 0:
        g = np.full(n_years, float(g))
    if g.shape[-1] < n_years:
        pad = np.repeat(g[..., -1:], n_years - g.shape[-1], axis=-1)
        g = np.concatenate([g, pad], axis=-1)
    return np.cumprod(1.0 + g[..., :n_years], axis=-1)


@dataclass(frozen=True)
class Liabilities:
    """Present value of the obligations, in COP, split by origin.

    Attributes:
        minimum: Policies at 1 SMMLV today.
        above: Policies above the minimum today, at their CPI-indexed value.
        floor: Extra cost of policies above the minimum that the floor lifts to ``S_t``.
    Each attribute is a scalar or an array over simulated paths.
    """

    minimum: FloatArray
    above: FloatArray
    floor: FloatArray

    @property
    def total(self) -> FloatArray:
        return self.minimum + self.above + self.floor


class IndexedValuation:
    """Fast valuation of the portfolio under any real minimum-wage path.

    For the policies above the minimum, ``sum_i pv_ij * max(m_i, s)`` is piecewise linear in
    ``s``; with the policies sorted by ``m`` and cumulative sums per year it is evaluated
    for many paths with one ``searchsorted``, without materialising paths x policies.
    """

    def __init__(
        self,
        ppv: PolicyPV,
        pension_smmlv: npt.ArrayLike,
        smmlv_cop: float,
        apply_floor: bool = True,
    ) -> None:
        m = np.asarray(pension_smmlv, dtype=float)
        if m.shape != (ppv.pv.shape[0],):
            raise ValueError("pension_smmlv must have one entry per policy")
        if np.any(m < 1.0):
            raise ValueError("Pensions below one minimum wage are not allowed")
        self.smmlv_cop = float(smmlv_cop)
        self.apply_floor = apply_floor
        self.n_years = ppv.n_years
        at_min = m == 1.0
        self.pv_minimum = ppv.pv[at_min].sum(axis=0)  # (n_years,)
        above_pv, above_m = ppv.pv[~at_min], m[~at_min]
        order = np.argsort(above_m, kind="stable")
        self.m_sorted = above_m[order]
        pv_sorted = above_pv[order]
        zeros = np.zeros((1, self.n_years))
        self.cum_pv = np.vstack([zeros, np.cumsum(pv_sorted, axis=0)])
        self.cum_pvm = np.vstack([zeros, np.cumsum(pv_sorted * self.m_sorted[:, None], axis=0)])
        self.pvm_above = self.cum_pvm[-1]  # (n_years,)

    def value(self, wage_level: npt.ArrayLike) -> Liabilities:
        """Liabilities for real wage levels ``S`` (shape ``(n_years,)`` or ``(paths, n_years)``)."""
        s = np.asarray(wage_level, dtype=float)
        if s.shape[-1] != self.n_years:
            raise ValueError(f"wage_level must have {self.n_years} adjustment years")
        minimum = s @ self.pv_minimum
        above = np.full(s.shape[:-1], self.pvm_above.sum())
        if self.apply_floor:
            k = np.searchsorted(self.m_sorted, s, side="left")  # policies with m < s
            cols = np.arange(self.n_years)
            lifted = s * self.cum_pv[k, cols] - self.cum_pvm[k, cols]
            floor = lifted.sum(axis=-1)
        else:
            floor = np.zeros(s.shape[:-1])
        c = self.smmlv_cop
        return Liabilities(minimum=c * minimum, above=c * above, floor=c * floor)


def policy_reserves(
    ppv: PolicyPV,
    pension_cop: npt.ArrayLike,
    pension_smmlv: npt.ArrayLike,
    wage_level: npt.ArrayLike,
    apply_floor: bool = True,
) -> FloatArray:
    """Reserve per policy (COP) for one deterministic wage path; used for SQL breakdowns."""
    m = np.asarray(pension_smmlv, dtype=float)
    s = np.asarray(wage_level, dtype=float)
    unit = np.asarray(pension_cop, dtype=float) / m  # COP per SMMLV, per policy
    at_min = (m == 1.0)[:, None]
    level = np.where(at_min, s[None, :], m[:, None])
    if apply_floor:
        level = np.maximum(level, s[None, :])
    return unit * (ppv.pv * level).sum(axis=1)


# --- Scenarios --------------------------------------------------------------------------


@dataclass(frozen=True)
class Scenario:
    """Deterministic scenario with a constant spread SMMLV - CPI (percentage points)."""

    name: str
    spread_pp: float
    label: str


def load_history(path: Path | str) -> pd.DataFrame:
    """Read the SMMLV/CPI history and add the spread in percentage points."""
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    hist = pd.read_csv(path)
    return hist.assign(spread_pp=hist["incremento_smmlv_pct"] - hist["inflacion_ipc_pct"])


def historical_mean_spread(history: pd.DataFrame, first: int, last: int) -> float:
    """Mean spread (pp) over ``first..last`` inclusive; raises if the window has no data."""
    window = history[history["anio"].between(first, last)]
    if window.empty:
        raise ValueError(f"No history between {first} and {last}")
    return float(window["spread_pp"].mean())


def _es(x: float) -> str:
    """Two decimals with a decimal comma, for Spanish labels."""
    return f"{x:.2f}".replace(".", ",")


def build_scenarios(
    spreads_pp: list[float], history: pd.DataFrame | None, window: tuple[int, int]
) -> list[Scenario]:
    """Fixed-spread scenarios plus the historical means (main window and including later years).

    If ``history`` is ``None`` or empty the historical scenarios are omitted.
    """
    scenarios = [Scenario(f"spread_{s:g}pp", s, f"+{s:g} pp") for s in spreads_pp]
    if history is None or history.empty:
        return scenarios
    first, last = window
    mean_main = historical_mean_spread(history, first, last)
    scenarios.append(
        Scenario("hist_main", mean_main, f"Histórico {first}-{last} (+{_es(mean_main)} pp)")
    )
    last_all = int(history["anio"].max())
    if last_all > last:
        mean_all = historical_mean_spread(history, first, last_all)
        scenarios.append(
            Scenario("hist_all", mean_all, f"Histórico {first}-{last_all} (+{_es(mean_all)} pp)")
        )
    return scenarios


def deterministic_results(
    valuation: IndexedValuation, scenarios: list[Scenario], cpi: float
) -> pd.DataFrame:
    """Total reserve per scenario and its increase over the base (spread 0), split by origin.

    ``increase_minimum_cop`` comes from policies at 1 SMMLV today; ``increase_floor_cop`` from
    policies above the minimum that the floor lifts. Both add up to ``increase_cop``.
    """
    base = valuation.value(np.ones(valuation.n_years))
    base_total = float(base.total)
    rows = []
    for sc in scenarios:
        s = wage_level_path(real_wage_growth(sc.spread_pp, cpi), valuation.n_years)
        liab = valuation.value(s)
        total = float(liab.total)
        rows.append(
            {
                "scenario": sc.name,
                "label": sc.label,
                "spread_pp": sc.spread_pp,
                "reserve_cop": total,
                "increase_cop": total - base_total,
                "increase_pct": (total / base_total - 1.0) * 100.0,
                "increase_minimum_cop": float(liab.minimum - base.minimum),
                "increase_floor_cop": float(liab.floor - base.floor),
            }
        )
    out = pd.DataFrame(rows)
    inc = out["increase_cop"].where(out["increase_cop"].abs() > 1e-6 * base_total)
    out["share_from_minimum"] = (out["increase_minimum_cop"] / inc).fillna(0.0)
    out["share_from_floor"] = (out["increase_floor_cop"] / inc).fillna(0.0)
    return out


# --- Stochastic model -------------------------------------------------------------------


@dataclass(frozen=True)
class AR1:
    """``x_t = mu + phi (x_{t-1} - mu) + sigma e_t``, in percentage points."""

    mu: float
    phi: float
    sigma: float

    def __post_init__(self) -> None:
        if not -1 < self.phi < 1:
            raise ValueError(f"AR(1) must be stationary, got phi = {self.phi:.3f}")
        if self.sigma < 0:
            raise ValueError("sigma must be non-negative")


def fit_ar1(x: npt.ArrayLike) -> tuple[AR1, FloatArray]:
    """OLS fit of an AR(1) on ``x``; returns the model and its residuals.

    Raises ``ValueError`` if the estimate is not stationary (|phi| >= 1).
    """
    x = np.asarray(x, dtype=float)
    if x.size < 5:
        raise ValueError("Need at least five observations to fit an AR(1)")
    y, lag = x[1:], x[:-1]
    X = np.column_stack([np.ones_like(lag), lag])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    a, phi = coef
    if not -1 < phi < 1:
        raise ValueError(f"AR(1) estimate is not stationary (phi = {phi:.3f})")
    sigma = float(np.sqrt(resid @ resid / (y.size - 2)))
    return AR1(mu=float(a / (1 - phi)), phi=float(phi), sigma=sigma), resid


@dataclass(frozen=True)
class StochasticModel:
    """Joint AR(1) model for the spread (SMMLV - CPI) and CPI inflation, both in pp.

    Innovations are bivariate normal with correlation ``rho``. The spread is floored at
    ``spread_floor_pp`` after simulation. ``spread_start`` and ``cpi_start`` are the last
    observed values; the first simulated year is the next adjustment.
    """

    spread: AR1
    cpi: AR1
    rho: float
    spread_start: float
    cpi_start: float
    spread_floor_pp: float | None = 0.0

    def __post_init__(self) -> None:
        if not -1 <= self.rho <= 1:
            raise ValueError("rho must be a correlation")

    def simulate(self, n_paths: int, n_years: int, seed: int) -> tuple[FloatArray, FloatArray]:
        """Simulate ``(spread_pp, cpi_pp)`` paths, each of shape ``(n_paths, n_years)``."""
        rng = np.random.default_rng(seed)
        z = rng.standard_normal((2, n_paths, n_years))
        e_spread = z[0]
        e_cpi = self.rho * z[0] + np.sqrt(1.0 - self.rho**2) * z[1]
        spread = _ar1_paths(self.spread, self.spread_start, e_spread)
        cpi = _ar1_paths(self.cpi, self.cpi_start, e_cpi)
        if self.spread_floor_pp is not None:
            spread = np.maximum(spread, self.spread_floor_pp)
        return spread, cpi

    def wage_levels(self, n_paths: int, n_years: int, seed: int) -> FloatArray:
        """Real minimum-wage paths ``S`` of shape ``(n_paths, n_years)``."""
        spread, cpi = self.simulate(n_paths, n_years, seed)
        return wage_level_path(real_wage_growth(spread, cpi / 100.0), n_years)


def _ar1_paths(model: AR1, start: float, shocks: FloatArray) -> FloatArray:
    """Vectorised over paths; the loop runs over years only."""
    out = np.empty_like(shocks)
    prev = np.full(shocks.shape[0], start, dtype=float)
    for t in range(shocks.shape[1]):
        prev = model.mu + model.phi * (prev - model.mu) + model.sigma * shocks[:, t]
        out[:, t] = prev
    return out


def calibrate(
    history: pd.DataFrame, window: tuple[int, int], cpi_anchor: float | None = None
) -> tuple[StochasticModel, dict[str, float]]:
    """Fit the spread and CPI AR(1) models on ``window`` of the history.

    ``cpi_anchor`` (in decimal, e.g. 0.03) replaces the estimated CPI mean, keeping the
    estimated persistence and volatility. Returns the model and a dict of diagnostics.
    """
    first, last = window
    w = history[history["anio"].between(first, last)].sort_values("anio")
    spread_model, e_s = fit_ar1(w["spread_pp"])
    cpi_model, e_c = fit_ar1(w["inflacion_ipc_pct"])
    cpi_mean_est = cpi_model.mu
    if cpi_anchor is not None:
        cpi_model = AR1(mu=cpi_anchor * 100.0, phi=cpi_model.phi, sigma=cpi_model.sigma)
    rho = float(np.corrcoef(e_s, e_c)[0, 1])
    model = StochasticModel(
        spread=spread_model,
        cpi=cpi_model,
        rho=rho,
        spread_start=float(w["spread_pp"].iloc[-1]),
        cpi_start=float(w["inflacion_ipc_pct"].iloc[-1]),
    )
    diagnostics = {
        "n_obs": float(len(w)),
        "spread_mean_sample": float(w["spread_pp"].mean()),
        "cpi_mean_estimated": cpi_mean_est,
    }
    return model, diagnostics
