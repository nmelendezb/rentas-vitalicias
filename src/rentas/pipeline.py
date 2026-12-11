"""End-to-end pipeline: build the DuckDB database and run the analysis (``make run``)."""

from __future__ import annotations

from rentas import db
from rentas.mortality import load_rv08, tables_to_frame


def build_database(path=db.DEFAULT_DB_PATH):
    """Create the database and load every input table. Returns the open connection."""
    con = db.connect(path)
    db.init_db(con)
    db.load_frame(con, "mortality", tables_to_frame(load_rv08()))
    return con


def main() -> None:
    con = build_database()
    print("Mortality tables loaded:")
    print(db.query(con, "mortality_summary").to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
