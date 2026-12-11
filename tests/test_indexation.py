"""Tests for the deterministic indexation scenarios and the minimum-wage floor."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from rentas import db
from rentas.config import value
from rentas.indexation import (
    IndexedValuation,
    Scenario,
    build_scenarios,
    deterministic_results,
    historical_mean_spread,
    load_history,
    policy_reserves,
    real_wage_growth,
    wage_level_path,
)
from rentas.pipeline import Model, build_model, run_deterministic

CPI = 0.03


@pytest.fixture(scope="module")
def model() -> Model:
    m = build_model(":memory:")
    yield m
    m.con.close()


@pytest.fixture(scope="module")
def valuation(model: Model) -> IndexedValuation:
    return model.valuation(apply_floor=True)


@pytest.fixture(scope="module")
def results(model: Model) -> pd.DataFrame:
    return run_deterministic(model)


def _brute_force(model: Model, s: np.ndarray, floor: bool) -> float:
    return float(
        policy_reserves(
            model.ppv, model.portfolio["pension_cop"], model.portfolio["pension_smmlv"], s, floor
        ).sum()
    )


# --- Growth paths -----------------------------------------------------------------------


def test_real_wage_growth_is_exact() -> None:
    g = real_wage_growth(2.0, CPI)
    assert 1 + g == pytest.approx((1 + CPI + 0.02) / (1 + CPI))
    assert real_wage_growth(0.0, CPI) == 0.0


def test_wage_level_path_includes_first_adjustment() -> None:
    np.testing.assert_allclose(wage_level_path(0.01, 3), [1.01, 1.01**2, 1.01**3])


def test_wage_level_path_pads_and_vectorizes() -> None:
    np.testing.assert_allclose(wage_level_path([0.1, 0.0], 4), [1.1, 1.1, 1.1, 1.1])
    paths = wage_level_path(np.array([[0.0] * 5, [0.01] * 5]), 5)
    assert paths.shape == (2, 5)
    np.testing.assert_allclose(paths[1], 1.01 ** np.arange(1, 6))


# --- Fast valuation vs brute force ------------------------------------------------------


@pytest.mark.parametrize("floor", [True, False])
@pytest.mark.parametrize("spread", [-1.0, 0.0, 1.0, 3.0, 8.0])
def test_fast_valuation_matches_policy_by_policy(model: Model, spread: float, floor: bool) -> None:
    s = wage_level_path(real_wage_growth(spread, CPI), model.ppv.n_years)
    fast = float(model.valuation(apply_floor=floor).value(s).total)
    assert fast == pytest.approx(_brute_force(model, s, floor), rel=1e-9)


def test_fast_valuation_on_random_paths(model: Model, valuation: IndexedValuation) -> None:
    rng = np.random.default_rng(0)
    growth = rng.normal(0.01, 0.03, size=(5, model.ppv.n_years))
    paths = wage_level_path(growth, model.ppv.n_years)
    totals = valuation.value(paths).total
    assert totals.shape == (5,)
    for path, total in zip(paths, totals, strict=True):
        assert total == pytest.approx(_brute_force(model, path, True), rel=1e-9)


def test_floor_only_adds_cost(model: Model) -> None:
    s = wage_level_path(real_wage_growth(2.0, CPI), model.ppv.n_years)
    with_floor = model.valuation(apply_floor=True).value(s)
    without = model.valuation(apply_floor=False).value(s)
    assert float(with_floor.floor) > 0
    assert float(without.floor) == 0
    assert float(with_floor.minimum) == pytest.approx(float(without.minimum))


def test_base_level_reproduces_base_reserve(model: Model, valuation: IndexedValuation) -> None:
    base_reserve = float(model.portfolio["pension_cop"].to_numpy() @ model.ppv.annuity_factor)
    total = float(valuation.value(np.ones(model.ppv.n_years)).total)
    assert total == pytest.approx(base_reserve, rel=1e-9)


def test_rejects_bad_inputs(model: Model, valuation: IndexedValuation) -> None:
    with pytest.raises(ValueError):
        valuation.value(np.ones(3))
    with pytest.raises(ValueError):
        IndexedValuation(model.ppv, np.full(model.ppv.pv.shape[0], 0.5), 1.0)
    with pytest.raises(ValueError):
        IndexedValuation(model.ppv, np.ones(4), 1.0)


# --- Scenario results -------------------------------------------------------------------


def test_zero_spread_has_zero_increase(results: pd.DataFrame) -> None:
    row = results.set_index("scenario").loc["spread_0pp"]
    assert row["increase_cop"] == pytest.approx(0.0, abs=1e-3 * row["reserve_cop"] * 1e-6)


def test_increase_grows_with_spread(results: pd.DataFrame) -> None:
    ordered = results.sort_values("spread_pp")
    assert ordered["reserve_cop"].is_monotonic_increasing


def test_increase_is_split_completely(results: pd.DataFrame) -> None:
    parts = results["increase_minimum_cop"] + results["increase_floor_cop"]
    np.testing.assert_allclose(parts, results["increase_cop"], rtol=1e-9, atol=1.0)
    positive = results[results["spread_pp"] > 0]
    np.testing.assert_allclose(
        positive["share_from_minimum"] + positive["share_from_floor"], 1.0, rtol=1e-9
    )
    assert (positive["share_from_minimum"] > 0.5).all()


def test_sql_segments_match_python(model: Model, results: pd.DataFrame) -> None:
    seg = db.query(model.con, "indexation_by_segment")
    inc = seg.pivot(index="scenario", columns="segment", values="increase_cop")
    res = results.set_index("scenario")
    np.testing.assert_allclose(
        inc["1 SMMLV"], res.loc[inc.index, "increase_minimum_cop"], rtol=1e-6, atol=1e3
    )
    np.testing.assert_allclose(
        inc["> 1 SMMLV"], res.loc[inc.index, "increase_floor_cop"], rtol=1e-6, atol=1e3
    )


# --- History and scenario construction --------------------------------------------------


@pytest.fixture(scope="module")
def history(model: Model) -> pd.DataFrame:
    return load_history(value(model.assumptions, "indexation.history_path"))


def test_history_spread(history: pd.DataFrame) -> None:
    row = history.set_index("anio").loc[2023]
    assert row["spread_pp"] == pytest.approx(16.0 - 13.12)


def test_historical_mean_window(history: pd.DataFrame) -> None:
    window = history[history["anio"].between(2004, 2025)]
    assert historical_mean_spread(history, 2004, 2025) == pytest.approx(window["spread_pp"].mean())
    assert historical_mean_spread(history, 2004, 2026) > historical_mean_spread(history, 2004, 2025)
    with pytest.raises(ValueError):
        historical_mean_spread(history, 1950, 1960)


def test_build_scenarios_with_and_without_history(history: pd.DataFrame) -> None:
    with_hist = build_scenarios([0, 1], history, (2004, 2025))
    assert [s.name for s in with_hist] == ["spread_0pp", "spread_1pp", "hist_main", "hist_all"]
    assert "2004-2025" in with_hist[2].label
    without = build_scenarios([0, 1], None, (2004, 2025))
    assert [s.name for s in without] == ["spread_0pp", "spread_1pp"]


def test_results_for_custom_scenarios(valuation: IndexedValuation) -> None:
    out = deterministic_results(valuation, [Scenario("x", 0.5, "x")], CPI)
    assert out.loc[0, "increase_cop"] > 0
