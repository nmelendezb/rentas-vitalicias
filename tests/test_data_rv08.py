"""Validation of the RV08 extraction (Superfinanciera, Resolución 1555 de 2010)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "raw" / "tabla_mortalidad_rentistas_rv08.csv"
HTML = ROOT / "data" / "raw" / "source" / "resolucion_superfinanciera_1555_2010.htm"
SEXES = ("h", "m")
# q(x) is published with 6 decimals, so |q - d/l| can be at most half a unit in the 6th place.
Q_ROUNDING_TOL = 0.5e-6 + 1e-12


@pytest.fixture(scope="module")
def rv08() -> pd.DataFrame:
    return pd.read_csv(CSV)


def _show(df: pd.DataFrame, mask: pd.Series) -> str:
    return "\n" + df.loc[mask].to_string()


def test_columns_and_age_range(rv08: pd.DataFrame) -> None:
    assert list(rv08.columns) == ["edad", "lx_h", "dx_h", "qx_h", "lx_m", "dx_m", "qx_m"]
    assert rv08["edad"].iloc[0] == 15
    assert rv08["edad"].iloc[-1] == 110
    assert (rv08[["lx_h", "lx_m"]].iloc[0] == 1_000_000).all()


def test_ages_are_consecutive(rv08: pd.DataFrame) -> None:
    gaps = rv08["edad"].diff().fillna(1) != 1
    assert not gaps.any(), _show(rv08, gaps)


@pytest.mark.parametrize("sex", SEXES)
def test_lx_recursion(rv08: pd.DataFrame, sex: str) -> None:
    lx, dx = rv08[f"lx_{sex}"], rv08[f"dx_{sex}"]
    bad = (lx.shift(-1) != lx - dx) & lx.shift(-1).notna()
    assert not bad.any(), _show(rv08, bad)


@pytest.mark.parametrize("sex", SEXES)
def test_qx_matches_dx_over_lx(rv08: pd.DataFrame, sex: str) -> None:
    lx, dx, qx = rv08[f"lx_{sex}"], rv08[f"dx_{sex}"], rv08[f"qx_{sex}"]
    bad = (qx - dx / lx).abs() > Q_ROUNDING_TOL
    assert not bad.any(), _show(rv08, bad)


@pytest.mark.parametrize("sex", SEXES)
def test_terminal_age_closes_table(rv08: pd.DataFrame, sex: str) -> None:
    last = rv08.iloc[-1]
    assert last[f"qx_{sex}"] == 1.0
    assert last[f"lx_{sex}"] == last[f"dx_{sex}"]


@pytest.mark.parametrize("sex", SEXES)
def test_qx_increasing_from_30(rv08: pd.DataFrame, sex: str) -> None:
    adult = rv08[rv08["edad"] >= 30]
    bad = adult[f"qx_{sex}"].diff().fillna(1) <= 0
    assert not bad.any(), _show(adult, bad)


def test_probabilities_in_unit_interval(rv08: pd.DataFrame) -> None:
    q = rv08[["qx_h", "qx_m"]].to_numpy()
    assert np.all((q > 0) & (q <= 1))


def test_csv_matches_source_html(rv08: pd.DataFrame) -> None:
    """Re-parse the archived HTML and check the CSV was produced from it unchanged."""
    pytest.importorskip("bs4")
    pytest.importorskip("lxml")
    spec = importlib.util.spec_from_file_location("fetch_data", ROOT / "scripts" / "fetch_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    parsed = module.parse_rv08(HTML.read_bytes())
    pd.testing.assert_frame_equal(parsed, rv08, check_dtype=False)
