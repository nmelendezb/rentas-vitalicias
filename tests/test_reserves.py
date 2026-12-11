"""Tests for the base reserve, per policy and aggregated (Python and SQL)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from rentas import db
from rentas.annuities import annuity_factor, joint_annuity_factor
from rentas.pipeline import Model, build_model
from rentas.reserves import base_reserves, policy_pv_matrix, total_reserve


@pytest.fixture(scope="module")
def model() -> Model:
    m = build_model(":memory:")
    yield m
    m.con.close()


@pytest.fixture(scope="module")
def reserves(model: Model) -> pd.DataFrame:
    return base_reserves(model.portfolio, model.ppv)


def test_total_equals_sum_of_individual_reserves(model: Model, reserves: pd.DataFrame) -> None:
    individual = model.portfolio["pension_cop"].to_numpy() * model.ppv.annuity_factor
    assert total_reserve(reserves) == pytest.approx(individual.sum(), rel=1e-12)
    sql_total = model.con.execute(
        "SELECT SUM(reserve_cop) FROM reserves WHERE scenario = 'base'"
    ).fetchone()[0]
    assert sql_total == pytest.approx(individual.sum(), rel=1e-12)


def test_one_reserve_per_policy(model: Model, reserves: pd.DataFrame) -> None:
    assert len(reserves) == len(model.portfolio)
    assert reserves["policy_id"].is_unique
    assert (reserves["reserve_cop"] > 0).all()


@pytest.mark.parametrize("has_spouse", [False, True])
def test_matrix_matches_annuity_functions(model: Model, has_spouse: bool) -> None:
    rate = model.ppv.rate
    sample = model.portfolio[model.portfolio["has_spouse"] == has_spouse].head(15)
    for idx, p in sample.iterrows():
        t = model.tables[p["sex"]]
        if has_spouse:
            ts = model.tables[p["spouse_sex"]]
            expected = joint_annuity_factor(t, p["age"], ts, int(p["spouse_age"]), rate)
        else:
            expected = annuity_factor(t, p["age"], rate)
        assert model.ppv.annuity_factor[idx] == pytest.approx(expected, rel=1e-12)


def test_spouse_increases_reserve(model: Model) -> None:
    """Same annuitant with and without spouse: the joint annuity is worth more."""
    single = model.portfolio.head(1).assign(has_spouse=False, spouse_sex=None, spouse_age=pd.NA)
    married = model.portfolio.head(1).assign(has_spouse=True, spouse_sex="F", spouse_age=60)
    married["sex"] = "M"
    single["sex"] = "M"
    a = policy_pv_matrix(single, model.tables, 0.04).annuity_factor[0]
    b = policy_pv_matrix(married, model.tables, 0.04).annuity_factor[0]
    assert b > a


def test_higher_rate_lowers_reserve(model: Model) -> None:
    sub = model.portfolio.head(200)
    low = policy_pv_matrix(sub, model.tables, 0.03).annuity_factor.sum()
    high = policy_pv_matrix(sub, model.tables, 0.05).annuity_factor.sum()
    assert low > high


def test_misaligned_inputs_rejected(model: Model) -> None:
    shuffled = model.portfolio.sample(frac=1.0, random_state=0)
    with pytest.raises(ValueError):
        base_reserves(shuffled, model.ppv)


def test_pv_matrix_rows_padded_with_zeros(model: Model) -> None:
    oldest = int(np.argmax(model.portfolio["age"].to_numpy() * ~model.portfolio["has_spouse"]))
    row = model.ppv.pv[oldest]
    assert row[-1] == 0.0


# --- SQL cuts ---------------------------------------------------------------------------


def test_summary_segments_add_up(model: Model, reserves: pd.DataFrame) -> None:
    summary = db.query(model.con, "reserves_summary", ["base"]).set_index("segment")
    total = total_reserve(reserves)
    assert summary.loc["Total", "reserve_cop"] == pytest.approx(total)
    parts = summary.loc[["1 SMMLV", "> 1 SMMLV"], "reserve_cop"].sum()
    assert parts == pytest.approx(total)
    assert summary["share_of_reserve"].loc[["1 SMMLV", "> 1 SMMLV"]].sum() == pytest.approx(1.0)
    assert summary.loc["Total", "share_of_reserve"] == pytest.approx(1.0)


def test_every_breakdown_dimension_adds_up(model: Model, reserves: pd.DataFrame) -> None:
    breakdown = db.query(model.con, "reserves_breakdown", ["base"])
    assert set(breakdown["dimension"]) == {"sex", "age_band", "pension_band", "spouse"}
    for dim, group in breakdown.groupby("dimension"):
        assert group["reserve_cop"].sum() == pytest.approx(total_reserve(reserves)), dim
        assert group["n_policies"].sum() == len(model.portfolio), dim
        assert group["share_of_reserve"].sum() == pytest.approx(1.0, abs=1e-3), dim


def test_reserve_factor_falls_with_age(model: Model) -> None:
    by_age = db.query(model.con, "reserves_breakdown", ["base"]).query("dimension == 'age_band'")
    assert by_age["mean_annuity_factor"].is_monotonic_decreasing
