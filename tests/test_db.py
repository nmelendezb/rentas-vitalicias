"""Tests for the DuckDB layer."""

from __future__ import annotations

import numpy as np
import pytest

from rentas import db
from rentas.mortality import load_rv08, tables_to_frame
from rentas.pipeline import build_database


@pytest.fixture()
def con():
    connection = build_database(":memory:")
    yield connection
    connection.close()


def test_mortality_round_trip(con) -> None:
    stored = con.execute("SELECT * FROM mortality ORDER BY sex, age").df()
    expected = tables_to_frame(load_rv08()).sort_values(["sex", "age"]).reset_index(drop=True)
    np.testing.assert_allclose(stored["qx"], expected["qx"])
    np.testing.assert_allclose(stored["lx"], expected["lx"])


def test_mortality_summary_query(con) -> None:
    summary = db.query(con, "mortality_summary")
    assert set(summary["sex"]) == {"M", "F"}
    assert (summary["omega"] == 110).all()
    # Women live longer: lower q65 and higher survival from 65 to 85.
    by_sex = summary.set_index("sex")
    assert by_sex.loc["F", "q65"] < by_sex.loc["M", "q65"]
    assert by_sex.loc["F", "p_65_to_85"] > by_sex.loc["M", "p_65_to_85"]


def test_schema_rejects_invalid_probability(con) -> None:
    with pytest.raises(Exception, match=r"CHECK|Constraint"):
        con.execute("INSERT INTO mortality VALUES ('X', 'M', 50, 1.5, 0.5)")


def test_init_db_is_idempotent(con) -> None:
    db.init_db(con)
    db.init_db(con)
    assert con.execute("SELECT COUNT(*) FROM mortality").fetchone()[0] == 0


def test_missing_sql_file() -> None:
    with pytest.raises(FileNotFoundError):
        db.sql_text("does_not_exist")
