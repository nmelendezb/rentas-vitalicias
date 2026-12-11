"""Tests for the sensitivity (tornado) analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from rentas.pipeline import Model, build_model, run_sensitivities
from rentas.risk import Sensitivity, sensitivities_frame


@pytest.fixture(scope="module")
def model() -> Model:
    m = build_model(":memory:")
    yield m
    m.con.close()


@pytest.fixture(scope="module")
def sens(model: Model) -> pd.DataFrame:
    return run_sensitivities(model)


def test_drivers_and_base(model: Model, sens: pd.DataFrame) -> None:
    assert set(sens["driver"]) == {
        "Tasa técnica real",
        "Mortalidad (q_x)",
        "Diferencial SMMLV − IPC",
    }
    base = float(model.portfolio["pension_cop"].to_numpy() @ model.ppv.annuity_factor)
    np.testing.assert_allclose(sens["base_cop"], base, rtol=1e-9)


def test_directions(sens: pd.DataFrame) -> None:
    by = sens.set_index("driver")
    # Lower rate, lower mortality and a larger spread all raise the reserve.
    for driver in by.index:
        assert by.loc[driver, "low_pct"] < 0 < by.loc[driver, "high_pct"], driver


def test_sorted_by_swing(sens: pd.DataFrame) -> None:
    assert sens["swing_cop"].is_monotonic_decreasing
    assert sens.loc[0, "driver"] == "Tasa técnica real"


def test_rate_effect_is_convex(sens: pd.DataFrame) -> None:
    """Value is convex in the rate: -100 bp adds more than +100 bp removes."""
    row = sens.set_index("driver").loc["Tasa técnica real"]
    assert row["high_pct"] > -row["low_pct"]


def test_spread_effect_matches_deterministic(sens: pd.DataFrame) -> None:
    from rentas.pipeline import run_deterministic

    det = run_deterministic(build_model(":memory:")).set_index("scenario")
    row = sens.set_index("driver").loc["Diferencial SMMLV − IPC"]
    assert row["high_pct"] == pytest.approx(det.loc["spread_1pp", "increase_pct"], rel=1e-9)


def test_sensitivity_dataclass() -> None:
    s = Sensitivity("x", "lo", "hi", 90.0, 120.0, 100.0)
    assert s.low_pct == pytest.approx(-10.0)
    assert s.high_pct == pytest.approx(20.0)
    assert s.swing == 30.0
    frame = sensitivities_frame([s, Sensitivity("y", "lo", "hi", 99.0, 101.0, 100.0)])
    assert frame["driver"].tolist() == ["x", "y"]
