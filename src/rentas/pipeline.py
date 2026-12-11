"""End-to-end pipeline: build the DuckDB database and run the analysis (``make run``)."""

from __future__ import annotations

from pathlib import Path

import duckdb

from rentas import db
from rentas.mortality import load_rv08, tables_to_frame
from rentas.portfolio import PortfolioSpec, generate_portfolio


def build_database(path: Path | str = db.DEFAULT_DB_PATH) -> duckdb.DuckDBPyConnection:
    """Create the database and load every input table. Returns the open connection."""
    con = db.connect(path)
    db.init_db(con)
    db.load_frame(con, "mortality", tables_to_frame(load_rv08()))
    db.load_frame(con, "policies", generate_portfolio(PortfolioSpec.from_assumptions()))
    return con


def main() -> None:
    con = build_database()
    for name in (
        "mortality_summary",
        "portfolio_by_sex",
        "portfolio_by_age_band",
        "portfolio_by_pension_band",
    ):
        print(f"\n== {name}")
        print(db.query(con, name).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
