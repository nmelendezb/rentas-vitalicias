"""Validation of the minimum-wage and CPI history (Actualícese / DANE)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SOURCE = RAW / "source"


@pytest.fixture(scope="module")
def wages() -> pd.DataFrame:
    return pd.read_csv(RAW / "salario_minimo_historico.csv")


@pytest.fixture(scope="module")
def inflation() -> pd.DataFrame:
    return pd.read_csv(RAW / "inflacion_ipc_anual.csv")


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    return pd.read_csv(RAW / "historico_smmlv_ipc.csv")


def _load_fetch_module():
    pytest.importorskip("bs4")
    pytest.importorskip("lxml")
    pytest.importorskip("openpyxl")
    spec = importlib.util.spec_from_file_location("fetch_data", ROOT / "scripts" / "fetch_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_history_columns(history: pd.DataFrame) -> None:
    assert list(history.columns) == ["anio", "incremento_smmlv_pct", "inflacion_ipc_pct"]
    assert history.notna().all().all()


@pytest.mark.parametrize("name", ["wages", "inflation", "history"])
def test_years_consecutive(name: str, request: pytest.FixtureRequest) -> None:
    df = request.getfixturevalue(name)
    gaps = df["anio"].diff().fillna(1) != 1
    assert not gaps.any(), "\n" + df.loc[gaps].to_string()


def test_minimum_wage_strictly_increasing(wages: pd.DataFrame) -> None:
    assert wages["smmlv_cop"].is_monotonic_increasing
    assert wages["smmlv_cop"].is_unique


def test_published_variation_matches_cop_values(wages: pd.DataFrame) -> None:
    """The published % is rounded to 1-2 decimals; it must agree with the COP values."""
    computed = (wages["smmlv_cop"] / wages["smmlv_cop"].shift(1) - 1) * 100
    diff = (computed - wages["variacion_publicada_pct"]).abs()
    bad = diff > 0.06
    assert not bad.iloc[1:].any(), "\n" + wages.assign(computed=computed).loc[bad].to_string()


def test_inflation_matches_index_levels(inflation: pd.DataFrame) -> None:
    """Dec-Dec inflation from the variations annex vs the December index levels."""
    checked = inflation.dropna(subset=["desde_indice_pct"])
    assert len(checked) >= 20
    diff = (checked["inflacion_ipc_pct"] - checked["desde_indice_pct"]).abs()
    bad = diff > 0.02  # index levels are published with 2 decimals
    assert not bad.any(), "\n" + checked.loc[bad].to_string()


def test_inflation_excludes_incomplete_year(inflation: pd.DataFrame) -> None:
    module = _load_fetch_module()
    if module.IPC_LAST_MONTH < 12:
        assert inflation["anio"].max() < module.IPC_LAST_YEAR


def test_history_pairs_wage_t_with_inflation_t_minus_1(
    history: pd.DataFrame, wages: pd.DataFrame, inflation: pd.DataFrame
) -> None:
    for row in history.itertuples():
        prev_inf = inflation.loc[inflation["anio"] == row.anio - 1, "inflacion_ipc_pct"].item()
        assert row.inflacion_ipc_pct == pytest.approx(prev_inf)
        w = wages.set_index("anio")["smmlv_cop"]
        assert row.incremento_smmlv_pct == pytest.approx(
            (w[row.anio] / w[row.anio - 1] - 1) * 100, abs=1e-4
        )


def test_csvs_match_archived_sources(
    wages: pd.DataFrame, inflation: pd.DataFrame, history: pd.DataFrame
) -> None:
    module = _load_fetch_module()
    if not module.SMMLV_HTML.exists():
        pytest.skip(
            "Actualícese page is not redistributed in the repo; run `make data` to fetch it"
        )
    parsed_wages = module.parse_minimum_wage(module.SMMLV_HTML.read_bytes())
    parsed_inf = module.parse_dane_inflation(module.IPC_VAR_XLSX, module.IPC_IDX_XLSX)
    pd.testing.assert_frame_equal(parsed_wages, wages, check_dtype=False)
    pd.testing.assert_frame_equal(parsed_inf, inflation, check_dtype=False)
    pd.testing.assert_frame_equal(
        module.build_history(parsed_wages, parsed_inf), history, check_dtype=False
    )
