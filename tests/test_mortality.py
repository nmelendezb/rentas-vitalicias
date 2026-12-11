"""Tests for rentas.mortality on the RV08 tables."""

from __future__ import annotations

import numpy as np
import pytest

from rentas.mortality import SEXES, MortalityTable, load_rv08


@pytest.fixture(scope="module")
def rv08() -> dict[str, MortalityTable]:
    return load_rv08()


@pytest.fixture(params=SEXES)
def table(request: pytest.FixtureRequest, rv08: dict[str, MortalityTable]) -> MortalityTable:
    return rv08[request.param]


SHOCKS = [0.0, 0.1, 0.2, 0.5, -0.3]


def test_rv08_shape(rv08: dict[str, MortalityTable]) -> None:
    for sex, t in rv08.items():
        assert t.sex == sex
        assert (t.min_age, t.omega) == (15, 110)


@pytest.mark.parametrize("s", SHOCKS)
def test_lx_non_increasing(table: MortalityTable, s: float) -> None:
    lx = table.shocked(s).lx()
    assert lx[0] == 1.0
    assert lx[-1] == 0.0
    assert np.all(np.diff(lx) <= 0)


@pytest.mark.parametrize("s", SHOCKS)
def test_q_omega_is_one(table: MortalityTable, s: float) -> None:
    assert table.shocked(s).qx[-1] == 1.0


@pytest.mark.parametrize("s", SHOCKS)
def test_px_in_unit_interval(table: MortalityTable, s: float) -> None:
    px = table.shocked(s).px
    assert np.all((px >= 0) & (px <= 1))


def test_longevity_shock_reduces_qx(table: MortalityTable) -> None:
    shocked = table.shocked(0.2)
    np.testing.assert_allclose(shocked.qx[:-1], table.qx[:-1] * 0.8)
    assert np.all(shocked.qx[:-1] < table.qx[:-1])
    assert shocked.complete_life_expectancy(65) > table.complete_life_expectancy(65)


def test_mortality_increase_is_capped(table: MortalityTable) -> None:
    worse = table.shocked(-5.0)
    assert np.all(worse.qx <= 1.0)
    assert np.all(worse.qx >= table.qx)


def test_zero_shock_is_identity(table: MortalityTable) -> None:
    np.testing.assert_array_equal(table.shocked(0.0).qx, table.qx)


def test_shocks_compound(table: MortalityTable) -> None:
    twice = table.shocked(0.1).shocked(0.1)
    np.testing.assert_allclose(twice.qx[:-1], table.qx[:-1] * 0.81)
    assert twice.shock == pytest.approx(0.19)


@pytest.mark.parametrize("s", [1.5, np.nan, np.inf])
def test_invalid_shock_rejected(table: MortalityTable, s: float) -> None:
    with pytest.raises(ValueError):
        table.shocked(s)


def test_udd_monthly_survival(table: MortalityTable) -> None:
    x = 65
    surv = table.monthly_survival(x)
    q = table.qx[x - table.min_age]
    np.testing.assert_allclose(surv[:13], 1.0 - np.arange(13) / 12 * q)
    assert surv[0] == 1.0
    assert surv[-1] == 0.0
    assert len(surv) == (table.omega + 1 - x) * 12 + 1
    assert np.all(np.diff(surv) <= 0)


def test_tpx_is_multiplicative(table: MortalityTable) -> None:
    lhs = table.tpx(60, 7.5)
    rhs = table.tpx(60, 3.0) * table.tpx(63, 4.5)
    assert lhs == pytest.approx(rhs)


def test_tpx_integer_matches_product_of_px(table: MortalityTable) -> None:
    x, n = 70, 10
    i = x - table.min_age
    assert table.tpx(x, n) == pytest.approx(np.prod(table.px[i : i + n]))


def test_tpx_beyond_omega_is_zero(table: MortalityTable) -> None:
    assert table.tpx(100, 20) == 0.0
    assert table.tpx(table.omega + 1, 0.5) == 0.0


def test_age_below_table_rejected(table: MortalityTable) -> None:
    with pytest.raises(ValueError):
        table.tpx(10, 1)


# e°(x) as published in Resolución 1555 de 2010 (rounded to one decimal).
PUBLISHED_COMPLETE_EXPECTANCY = {
    "M": {15: 64.8, 16: 63.9, 17: 62.9, 107: 1.3, 108: 1.1, 109: 0.9, 110: 0.5},
    "F": {15: 70.0, 16: 69.1, 17: 68.1, 107: 1.3, 108: 1.1, 109: 0.9, 110: 0.5},
}


@pytest.mark.parametrize("sex", SEXES)
def test_complete_expectancy_matches_published(rv08: dict[str, MortalityTable], sex: str) -> None:
    """UDD life expectancy reproduces the e°(x) column printed in the resolution."""
    for age, published in PUBLISHED_COMPLETE_EXPECTANCY[sex].items():
        assert rv08[sex].complete_life_expectancy(age) == pytest.approx(published, abs=0.05)


def test_complete_vs_curtate_expectancy_under_udd(table: MortalityTable) -> None:
    for x in (20, 65, 90):
        e_complete = table.complete_life_expectancy(x)
        assert e_complete == pytest.approx(table.curtate_life_expectancy(x) + 0.5)


def test_fractional_age_expectancy_is_continuous(table: MortalityTable) -> None:
    assert table.complete_life_expectancy(65.0) == pytest.approx(
        table.complete_life_expectancy(65.0 + 1e-9), abs=1e-6
    )


@pytest.mark.parametrize(
    "qx",
    [
        np.array([0.1, 0.5]),  # does not close with q = 1
        np.array([0.1, -0.1, 1.0]),
        np.array([0.1, 1.2, 1.0]),
        np.array([1.0]),
    ],
)
def test_invalid_tables_rejected(qx: np.ndarray) -> None:
    with pytest.raises(ValueError):
        MortalityTable("bad", "M", 60, qx)


def test_invalid_sex_rejected() -> None:
    with pytest.raises(ValueError):
        MortalityTable("bad", "X", 60, np.array([0.5, 1.0]))


def test_to_frame_reconciles(table: MortalityTable) -> None:
    df = table.to_frame()
    np.testing.assert_allclose(df["lx"].iloc[1:].to_numpy(), (df["lx"] - df["dx"]).iloc[:-1])


def test_constant_force_within_year(table: MortalityTable) -> None:
    cf = table.with_fractional("constant_force")
    x, q = 70, table.qx[70 - table.min_age]
    assert cf.tpx(x, 0.5) == pytest.approx((1 - q) ** 0.5)
    assert cf.tpx(x, 1.0) == pytest.approx(table.tpx(x, 1.0))
    # Constant force puts more deaths early in the year than UDD.
    assert cf.tpx(x, 0.5) < table.tpx(x, 0.5)


def test_constant_force_survives_shock(table: MortalityTable) -> None:
    assert table.with_fractional("constant_force").shocked(0.1).fractional == "constant_force"


def test_invalid_fractional_rejected(table: MortalityTable) -> None:
    with pytest.raises(ValueError):
        table.with_fractional("balducci")


def test_closed_form_expectancy_requires_udd(table: MortalityTable) -> None:
    with pytest.raises(NotImplementedError):
        table.with_fractional("constant_force").complete_life_expectancy(65)
