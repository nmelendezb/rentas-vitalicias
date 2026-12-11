"""Tests for the stochastic indexation model and the risk measures."""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from rentas.config import value
from rentas.indexation import (
    AR1,
    Scenario,
    StochasticModel,
    calibrate,
    deterministic_results,
    fit_ar1,
    load_history,
)
from rentas.pipeline import Model, build_model, run_stochastic, stochastic_model, stochastic_table
from rentas.risk import summarize, tail_value_at_risk, value_at_risk


@pytest.fixture(scope="module")
def model() -> Model:
    m = build_model(":memory:")
    yield m
    m.con.close()


@pytest.fixture(scope="module")
def history(model: Model) -> pd.DataFrame:
    return load_history(value(model.assumptions, "indexation.history_path"))


# --- AR(1) ------------------------------------------------------------------------------


def test_fit_ar1_recovers_parameters() -> None:
    true = AR1(mu=2.0, phi=0.6, sigma=1.0)
    sm = StochasticModel(true, AR1(3.0, 0.0, 0.0), 0.0, 2.0, 3.0, spread_floor_pp=None)
    spread, _ = sm.simulate(1, 20_000, seed=1)
    fitted, resid = fit_ar1(spread[0])
    assert fitted.mu == pytest.approx(2.0, abs=0.05)
    assert fitted.phi == pytest.approx(0.6, abs=0.02)
    assert fitted.sigma == pytest.approx(1.0, abs=0.02)
    assert resid.size == 19_999


def test_fit_ar1_rejects_explosive_and_short_series() -> None:
    with pytest.raises(ValueError, match="stationary"):
        fit_ar1(1.5 ** np.arange(12))
    with pytest.raises(ValueError):
        fit_ar1([1.0, 2.0, 3.0])


@pytest.mark.parametrize(("phi", "sigma"), [(1.0, 1.0), (-1.2, 1.0), (0.5, -1.0)])
def test_ar1_validation(phi: float, sigma: float) -> None:
    with pytest.raises(ValueError):
        AR1(0.0, phi, sigma)


# --- Calibration on the real history ----------------------------------------------------


def test_calibration_main_window(history: pd.DataFrame) -> None:
    sm, diag = calibrate(history, (2004, 2025), cpi_anchor=0.03)
    assert 0 < sm.spread.phi < 1
    assert sm.spread.sigma > 0
    assert sm.cpi.mu == pytest.approx(3.0)
    assert sm.spread_start == pytest.approx(4.30, abs=0.01)  # 2025: 9.5 - 5.2
    assert diag["n_obs"] == 22
    assert diag["cpi_mean_estimated"] > 3.0


def test_calibration_with_2026_is_not_stationary(history: pd.DataFrame) -> None:
    """The 2026 jump makes the OLS AR(1) explosive: documented reason to exclude it."""
    with pytest.raises(ValueError, match="stationary"):
        calibrate(history, (2004, 2026))


# --- Simulation -------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sm(model: Model) -> StochasticModel:
    return stochastic_model(model)[0]


def test_simulation_shapes_seed_and_floor(sm: StochasticModel) -> None:
    a, b = sm.simulate(500, 40, seed=7)
    c, _ = sm.simulate(500, 40, seed=7)
    assert a.shape == b.shape == (500, 40)
    np.testing.assert_array_equal(a, c)
    assert a.min() >= sm.spread_floor_pp


def test_simulation_moments(sm: StochasticModel) -> None:
    free = dataclasses.replace(sm, spread_floor_pp=None)
    spread, cpi = free.simulate(40_000, 40, seed=3)
    assert spread[:, -1].mean() == pytest.approx(sm.spread.mu, abs=0.05)
    long_run_sd = sm.spread.sigma / np.sqrt(1 - sm.spread.phi**2)
    assert spread[:, -1].std() == pytest.approx(long_run_sd, rel=0.03)
    assert cpi[:, -1].mean() == pytest.approx(3.0, abs=0.1)
    e_s = spread[:, 1:] - sm.spread.mu - sm.spread.phi * (spread[:, :-1] - sm.spread.mu)
    e_c = cpi[:, 1:] - sm.cpi.mu - sm.cpi.phi * (cpi[:, :-1] - sm.cpi.mu)
    assert np.corrcoef(e_s.ravel(), e_c.ravel())[0, 1] == pytest.approx(sm.rho, abs=0.02)


def test_zero_volatility_reproduces_deterministic(model: Model) -> None:
    """sigma = 0 and start at the mean: Monte Carlo collapses to a constant-spread scenario."""
    flat = StochasticModel(AR1(2.0, 0.5, 0.0), AR1(3.0, 0.5, 0.0), 0.0, 2.0, 3.0)
    val = model.valuation()
    from rentas.indexation import real_wage_growth, wage_level_path

    spread, cpi = flat.simulate(3, val.n_years, seed=0)
    s = wage_level_path(real_wage_growth(spread, cpi / 100), val.n_years)
    totals = val.value(s).total
    det = deterministic_results(val, [Scenario("x", 2.0, "x")], 0.03)
    np.testing.assert_allclose(totals, det.loc[0, "reserve_cop"], rtol=1e-12)


def test_invalid_correlation() -> None:
    with pytest.raises(ValueError):
        StochasticModel(AR1(2, 0.5, 1), AR1(3, 0.5, 1), 1.5, 2, 3)


# --- Risk measures ----------------------------------------------------------------------


def test_var_and_tvar_on_known_sample() -> None:
    losses = np.arange(1, 1001, dtype=float)
    assert value_at_risk(losses, 0.995) == 996.0
    assert tail_value_at_risk(losses, 0.995) == pytest.approx(np.mean([996, 997, 998, 999, 1000]))
    with pytest.raises(ValueError):
        value_at_risk(losses, 1.0)


def test_summary_relations() -> None:
    rng = np.random.default_rng(0)
    s = summarize(rng.normal(10, 2, 50_000), 0.995)
    assert s.tvar >= s.var >= s.mean
    assert s.capital == pytest.approx(s.var - s.mean)
    assert s.var == pytest.approx(10 + 2.5758 * 2, abs=0.1)  # normal quantile
    assert s.mean_std_error == pytest.approx(2 / np.sqrt(50_000), rel=0.05)


# --- Pipeline run -----------------------------------------------------------------------


@pytest.fixture(scope="module")
def runs(model: Model):
    return run_stochastic(model, n_paths=2_000)


def test_runs_and_table(runs) -> None:
    assert [r.name for r in runs] == ["main", "stress"]
    main, stress = runs
    assert main.shortfall_cop.shape == (2_000,)
    assert stress.summary.mean > main.summary.mean
    assert main.summary.var > main.summary.mean
    table = stochastic_table(runs)
    assert set(table["run"]) == {"main", "stress"}
    assert (table["capital_pct_base"] > 0).all()
    assert table.loc[0, "capital_pct_base"] == pytest.approx(
        main.summary.capital / main.base_total * 100
    )


def test_monte_carlo_is_stable_across_seeds(model: Model) -> None:
    a = run_stochastic(model, n_paths=4_000)[0].summary
    other = dataclasses.replace(model, assumptions=_with_seed(model.assumptions, 99))
    b = run_stochastic(other, n_paths=4_000)[0].summary
    tolerance = 4 * np.hypot(a.mean_std_error, b.mean_std_error)
    assert abs(a.mean - b.mean) < tolerance


def _with_seed(tree: dict, seed: int) -> dict:
    import copy

    out = copy.deepcopy(tree)
    out["stochastic"]["seed"]["value"] = seed
    return out


def test_uncalibrated_parameters_are_used(model: Model) -> None:
    import copy

    tree = copy.deepcopy(model.assumptions)
    tree["stochastic"]["calibrate"]["value"] = False
    sm, diag = stochastic_model(dataclasses.replace(model, assumptions=tree))
    assert diag == {}
    assert sm.spread.mu == value(tree, "stochastic.spread_mu_pp")
    assert sm.rho == value(tree, "stochastic.shock_correlation")
