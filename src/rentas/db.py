"""DuckDB connection and execution of the SQL files in ``sql/``."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from rentas.config import ROOT

SQL_DIR = ROOT / "sql"
DEFAULT_DB_PATH = ROOT / "data" / "processed" / "rentas.duckdb"
# Drop order respects dependencies (dependants first).
PROJECT_TABLES = ("reserves", "policies", "mortality")


def connect(path: Path | str = DEFAULT_DB_PATH) -> duckdb.DuckDBPyConnection:
    """Open (or create) the database. Pass ``":memory:"`` for an in-memory database."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path))


def sql_text(name: str) -> str:
    """Return the contents of ``sql/<name>.sql``."""
    path = SQL_DIR / f"{name}.sql"
    if not path.exists():
        raise FileNotFoundError(f"No SQL file named '{name}' in {SQL_DIR}")
    return path.read_text(encoding="utf-8")


def run_script(con: duckdb.DuckDBPyConnection, name: str) -> None:
    """Execute every statement of ``sql/<name>.sql`` (DDL, inserts...)."""
    con.execute(sql_text(name))


def query(con: duckdb.DuckDBPyConnection, name: str, params: list | None = None) -> pd.DataFrame:
    """Run the single ``SELECT`` in ``sql/<name>.sql`` and return a DataFrame."""
    return con.execute(sql_text(name), params or []).df()


def init_db(con: duckdb.DuckDBPyConnection) -> None:
    """Drop the project tables and recreate them from ``sql/schema.sql``."""
    con.execute("DROP VIEW IF EXISTS policies_banded")
    for table in PROJECT_TABLES:
        con.execute(f"DROP TABLE IF EXISTS {table}")
    run_script(con, "schema")


def load_frame(con: duckdb.DuckDBPyConnection, table: str, frame: pd.DataFrame) -> None:
    """Insert a DataFrame into an existing table, matching columns by name."""
    con.register("_incoming", frame)
    try:
        cols = ", ".join(frame.columns)
        con.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM _incoming")
    finally:
        con.unregister("_incoming")
