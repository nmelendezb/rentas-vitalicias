"""End-to-end pipeline: build the DuckDB database and run the analysis (``make run``)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from rentas import db
from rentas.config import load_assumptions, value
from rentas.mortality import MortalityTable, load_rv08, tables_to_frame
from rentas.portfolio import PortfolioSpec, generate_portfolio
from rentas.reserves import PolicyPV, base_reserves, policy_pv_matrix


@dataclass
class Model:
    """Inputs and intermediate results shared by the analysis steps."""

    con: duckdb.DuckDBPyConnection
    assumptions: dict
    tables: dict[str, MortalityTable]
    portfolio: pd.DataFrame
    ppv: PolicyPV


def build_model(path: Path | str = db.DEFAULT_DB_PATH) -> Model:
    """Create the database, load inputs and compute the base reserve."""
    assumptions = load_assumptions()
    con = db.connect(path)
    db.init_db(con)
    tables = load_rv08()
    db.load_frame(con, "mortality", tables_to_frame(tables))
    portfolio = generate_portfolio(PortfolioSpec.from_assumptions(assumptions))
    db.load_frame(con, "policies", portfolio)
    rate = value(assumptions, "annuity.technical_rate_real")
    start = value(assumptions, "valuation.first_payment_month")
    ppv = policy_pv_matrix(portfolio, tables, rate, start_month=start)
    db.load_frame(con, "reserves", base_reserves(portfolio, ppv))
    return Model(con, assumptions, tables, portfolio, ppv)


def build_database(path: Path | str = db.DEFAULT_DB_PATH) -> duckdb.DuckDBPyConnection:
    """Build everything and return only the open connection."""
    return build_model(path).con


def main() -> None:
    model = build_model()
    con = model.con
    for name in (
        "mortality_summary",
        "portfolio_by_sex",
        "portfolio_by_age_band",
        "portfolio_by_pension_band",
    ):
        print(f"\n== {name}")
        print(db.query(con, name).to_string(index=False))
    for name in ("reserves_summary", "reserves_breakdown"):
        print(f"\n== {name} (base)")
        print(db.query(con, name, ["base"]).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
