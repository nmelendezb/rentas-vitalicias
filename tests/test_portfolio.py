"""Tests for the synthetic (ILLUSTRATIVE) portfolio and its SQL summaries."""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from rentas import db
from rentas.portfolio import (
    DATA_LABEL,
    PORTFOLIO_COLUMNS,
    PortfolioSpec,
    generate_portfolio,
    reference_smmlv,
)

SMMLV = 1_000_000.0  # round number for tests; the pipeline uses the real 2026 value


@pytest.fixture(scope="module")
def spec() -> PortfolioSpec:
    return PortfolioSpec.from_assumptions()


@pytest.fixture(scope="module")
def portfolio(spec: PortfolioSpec) -> pd.DataFrame:
    return generate_portfolio(spec, smmlv_cop=SMMLV)


def test_size_columns_and_label(portfolio: pd.DataFrame, spec: PortfolioSpec) -> None:
    assert len(portfolio) == spec.n_policies == 5000
    assert list(portfolio.columns) == PORTFOLIO_COLUMNS
    assert DATA_LABEL == "ILUSTRATIVO"
    assert (portfolio["data_label"] == DATA_LABEL).all()
    assert portfolio["policy_id"].is_unique


def test_reproducible_with_seed(spec: PortfolioSpec, portfolio: pd.DataFrame) -> None:
    pd.testing.assert_frame_equal(generate_portfolio(spec, smmlv_cop=SMMLV), portfolio)


def test_other_seed_differs(spec: PortfolioSpec, portfolio: pd.DataFrame) -> None:
    other = generate_portfolio(dataclasses.replace(spec, seed=spec.seed + 1), smmlv_cop=SMMLV)
    assert not other["age"].equals(portfolio["age"])


def test_ages_within_bounds(portfolio: pd.DataFrame, spec: PortfolioSpec) -> None:
    assert portfolio["age"].between(spec.age_min, spec.age_max).all()
    spouses = portfolio["spouse_age"].dropna()
    assert spouses.between(18, 105).all()


def test_spouse_fields_consistent(portfolio: pd.DataFrame) -> None:
    with_spouse = portfolio[portfolio["has_spouse"]]
    without = portfolio[~portfolio["has_spouse"]]
    assert with_spouse[["spouse_sex", "spouse_age"]].notna().all().all()
    assert without[["spouse_sex", "spouse_age"]].isna().all().all()
    assert (with_spouse["spouse_sex"] != with_spouse["sex"]).all()


def test_large_mass_exactly_at_minimum(portfolio: pd.DataFrame, spec: PortfolioSpec) -> None:
    share = portfolio["at_minimum"].mean()
    assert share == pytest.approx(spec.share_minimum_pension, abs=0.03)
    assert (portfolio.loc[portfolio["at_minimum"], "pension_smmlv"] == 1.0).all()
    above = portfolio.loc[~portfolio["at_minimum"], "pension_smmlv"]
    assert (above >= 1.01).all()


def test_pension_bounds_and_cop(portfolio: pd.DataFrame, spec: PortfolioSpec) -> None:
    assert portfolio["pension_smmlv"].between(1.0, spec.max_pension_smmlv).all()
    np.testing.assert_allclose(portfolio["pension_cop"], portfolio["pension_smmlv"] * SMMLV)


def test_sex_mix_and_marriage_rates(portfolio: pd.DataFrame, spec: PortfolioSpec) -> None:
    assert (portfolio["sex"] == "M").mean() == pytest.approx(spec.share_male, abs=0.03)
    married = portfolio.groupby("sex")["has_spouse"].mean()
    assert married["M"] == pytest.approx(spec.married_prob_male, abs=0.04)
    assert married["F"] == pytest.approx(spec.married_prob_female, abs=0.04)


def test_spec_overrides_and_validation(spec: PortfolioSpec) -> None:
    small = PortfolioSpec.from_assumptions(n_policies=10)
    assert len(generate_portfolio(small, smmlv_cop=SMMLV)) == 10
    with pytest.raises(ValueError):
        dataclasses.replace(spec, share_minimum_pension=1.5)
    with pytest.raises(ValueError):
        dataclasses.replace(spec, age_min=90, age_max=80)


def test_reference_smmlv_is_real_2026_value() -> None:
    assert reference_smmlv(2026) == 1_750_905
    with pytest.raises(KeyError):
        reference_smmlv(1900)


# --- DuckDB -----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def con(portfolio: pd.DataFrame):
    connection = db.connect(":memory:")
    db.init_db(connection)
    db.load_frame(connection, "policies", portfolio)
    yield connection
    connection.close()


@pytest.mark.parametrize(
    "name", ["portfolio_by_sex", "portfolio_by_age_band", "portfolio_by_pension_band"]
)
def test_summaries_add_up(con, portfolio: pd.DataFrame, name: str) -> None:
    summary = db.query(con, name)
    assert summary["n_policies"].sum() == len(portfolio)
    pension_col = "monthly_pension_cop"
    assert summary[pension_col].sum() == pytest.approx(portfolio["pension_cop"].sum())


def test_pension_band_shares(con) -> None:
    summary = db.query(con, "portfolio_by_pension_band")
    assert summary["share_policies"].sum() == pytest.approx(1.0, abs=1e-3)
    assert summary["pension_band"].iloc[0] == "1 SMMLV"
    assert summary["share_policies"].iloc[0] > 0.5


def test_age_bands_ordered_and_complete(con) -> None:
    summary = db.query(con, "portfolio_by_age_band")
    assert summary["age_band"].tolist() == [
        "<60",
        "60-64",
        "65-69",
        "70-74",
        "75-79",
        "80-84",
        "85+",
    ]
    assert (summary["n_male"] + summary["n_female"] == summary["n_policies"]).all()


def test_schema_rejects_pension_below_minimum(con) -> None:
    with pytest.raises(Exception, match=r"CHECK|Constraint"):
        con.execute(
            "INSERT INTO policies VALUES (99999, 'M', 70, false, NULL, NULL, 0.9, 1, false, "
            "'ILUSTRATIVO')"
        )
