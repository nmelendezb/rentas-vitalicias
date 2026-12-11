"""End-to-end pipeline: build the DuckDB database and run the analysis (``make run``)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from rentas import db
from rentas.config import load_assumptions, value
from rentas.indexation import (
    IndexedValuation,
    build_scenarios,
    deterministic_results,
    load_history,
    policy_reserves,
    real_wage_growth,
    wage_level_path,
)
from rentas.mortality import MortalityTable, load_rv08, tables_to_frame
from rentas.portfolio import PortfolioSpec, generate_portfolio, reference_smmlv
from rentas.reserves import PolicyPV, base_reserves, policy_pv_matrix


@dataclass
class Model:
    """Inputs and intermediate results shared by the analysis steps."""

    con: duckdb.DuckDBPyConnection
    assumptions: dict
    tables: dict[str, MortalityTable]
    portfolio: pd.DataFrame
    ppv: PolicyPV
    smmlv_cop: float

    def valuation(self, apply_floor: bool | None = None) -> IndexedValuation:
        """Indexed valuation of the portfolio (floor setting from the assumptions by default)."""
        if apply_floor is None:
            apply_floor = value(self.assumptions, "indexation.apply_minimum_wage_floor")
        return IndexedValuation(
            self.ppv, self.portfolio["pension_smmlv"], self.smmlv_cop, apply_floor=apply_floor
        )


def run_deterministic(model: Model) -> pd.DataFrame:
    """Phase 5: fixed-spread and historical scenarios; stores per-policy reserves in DuckDB."""
    a = model.assumptions
    history = load_history(value(a, "indexation.history_path"))
    scenarios = build_scenarios(
        value(a, "indexation.deterministic_spreads_pp"),
        history,
        tuple(value(a, "indexation.history_main_window")),
    )
    cpi = value(a, "indexation.cpi_long_run")
    floor = value(a, "indexation.apply_minimum_wage_floor")
    results = deterministic_results(model.valuation(), scenarios, cpi)
    model.con.execute("DELETE FROM reserves WHERE scenario <> 'base'")
    for sc in scenarios:
        s = wage_level_path(real_wage_growth(sc.spread_pp, cpi), model.ppv.n_years)
        res = policy_reserves(
            model.ppv, model.portfolio["pension_cop"], model.portfolio["pension_smmlv"], s, floor
        )
        frame = pd.DataFrame(
            {
                "scenario": sc.name,
                "policy_id": model.ppv.policy_id,
                "annuity_factor": res / model.portfolio["pension_cop"].to_numpy(),
                "reserve_cop": res,
            }
        )
        db.load_frame(model.con, "reserves", frame)
    return results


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
    smmlv = reference_smmlv(value(assumptions, "portfolio.smmlv_reference_year"))
    return Model(con, assumptions, tables, portfolio, ppv, smmlv)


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
    print("\n== deterministic indexation scenarios")
    print(run_deterministic(model).drop(columns="label").to_string(index=False))
    print("\n== indexation_by_segment")
    print(db.query(con, "indexation_by_segment").to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
