"""End-to-end pipeline: build the DuckDB database and run the analysis (``make run``)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from rentas import db
from rentas.config import load_assumptions, value
from rentas.indexation import (
    AR1,
    IndexedValuation,
    StochasticModel,
    build_scenarios,
    calibrate,
    deterministic_results,
    load_history,
    policy_reserves,
    real_wage_growth,
    wage_level_path,
)
from rentas.mortality import MortalityTable, load_rv08, tables_to_frame
from rentas.portfolio import PortfolioSpec, generate_portfolio, reference_smmlv
from rentas.reserves import PolicyPV, base_reserves, policy_pv_matrix
from rentas.risk import RiskSummary, Sensitivity, sensitivities_frame, summarize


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


@dataclass
class StochasticRun:
    """Result of one Monte Carlo run."""

    name: str
    label: str
    model: StochasticModel
    spread_pp: np.ndarray  # simulated spread paths (n_paths, n_years)
    shortfall_cop: np.ndarray  # simulated PV minus base reserve, per path
    summary: RiskSummary
    base_total: float


def stochastic_model(model: Model) -> tuple[StochasticModel, dict[str, float]]:
    """Calibrated (or configured) joint AR(1) model from the assumptions."""
    a = model.assumptions
    anchor = value(a, "indexation.cpi_long_run")
    cpi_anchor = anchor if value(a, "stochastic.cpi_mean_anchor") else None
    history = load_history(value(a, "indexation.history_path"))
    window = tuple(value(a, "stochastic.calibration_window"))
    if value(a, "stochastic.calibrate"):
        sm, diag = calibrate(history, window, cpi_anchor=cpi_anchor)
    else:
        last = history[history["anio"] <= window[1]].iloc[-1]
        sm = StochasticModel(
            spread=AR1(
                value(a, "stochastic.spread_mu_pp"),
                value(a, "stochastic.spread_phi"),
                value(a, "stochastic.spread_sigma_pp"),
            ),
            cpi=AR1(
                anchor * 100.0,
                value(a, "stochastic.cpi_phi"),
                value(a, "stochastic.cpi_sigma_pp"),
            ),
            rho=value(a, "stochastic.shock_correlation"),
            spread_start=float(last["spread_pp"]),
            cpi_start=float(last["inflacion_ipc_pct"]),
        )
        diag = {}
    sm = replace(sm, spread_floor_pp=value(a, "stochastic.spread_floor_pp"))
    return sm, diag


def run_stochastic(model: Model, n_paths: int | None = None) -> list[StochasticRun]:
    """Phase 6: Monte Carlo of the obligations, main calibration and stress start."""
    a = model.assumptions
    n_paths = n_paths or value(a, "stochastic.n_paths")
    seed = value(a, "stochastic.seed")
    level = value(a, "stochastic.confidence")
    sm, _ = stochastic_model(model)
    history = load_history(value(a, "indexation.history_path")).set_index("anio")
    stress_year = value(a, "stochastic.stress_start_year")
    stressed = replace(sm, spread_start=float(history.loc[stress_year, "spread_pp"]))
    window = value(a, "stochastic.calibration_window")
    val = model.valuation()
    base_total = float(val.value(np.ones(val.n_years)).total)
    runs = []
    for name, label, m in (
        ("main", f"AR(1) calibrado {window[0]}-{window[1]}", sm),
        ("stress", f"Estrés: arranque en el diferencial de {stress_year}", stressed),
    ):
        spread, cpi = m.simulate(n_paths, val.n_years, seed)
        s = wage_level_path(real_wage_growth(spread, cpi / 100.0), val.n_years)
        shortfall = val.value(s).total - base_total
        summary = summarize(shortfall, level)
        runs.append(StochasticRun(name, label, m, spread, shortfall, summary, base_total))
    return runs


def stochastic_table(runs: list[StochasticRun]) -> pd.DataFrame:
    """One row per run with the risk measures in COP and as % of the base reserve."""
    rows = []
    for r in runs:
        d = r.summary.as_dict()
        row = {"run": r.name, "label": r.label, **d}
        for key in ("mean", "std", "var", "tvar", "capital"):
            row[f"{key}_pct_base"] = d[key] / r.base_total * 100.0
        row.update(
            spread_mu=r.model.spread.mu,
            spread_phi=r.model.spread.phi,
            spread_sigma=r.model.spread.sigma,
            spread_start=r.model.spread_start,
            cpi_mu=r.model.cpi.mu,
            cpi_phi=r.model.cpi.phi,
            cpi_sigma=r.model.cpi.sigma,
            rho=r.model.rho,
            base_reserve_cop=r.base_total,
        )
        rows.append(row)
    return pd.DataFrame(rows)


def run_sensitivities(model: Model) -> pd.DataFrame:
    """Phase 7: tornado of the total reserve (base: real rate, RV08, spread 0)."""
    a = model.assumptions
    rate = value(a, "annuity.technical_rate_real")
    start = value(a, "valuation.first_payment_month")
    cpi = value(a, "indexation.cpi_long_run")
    floor = value(a, "indexation.apply_minimum_wage_floor")
    shift = value(a, "sensitivities.rate_shift_bp") / 10_000
    shock = value(a, "sensitivities.longevity_shock")
    d_pp = value(a, "sensitivities.spread_shift_pp")
    m = model.portfolio["pension_smmlv"]

    def total(tables=None, r=rate, spread_pp=0.0) -> float:
        ppv = model.ppv
        if tables is not None or r != rate:
            ppv = policy_pv_matrix(model.portfolio, tables or model.tables, r, start_month=start)
        val = IndexedValuation(ppv, m, model.smmlv_cop, apply_floor=floor)
        s = wage_level_path(real_wage_growth(spread_pp, cpi), ppv.n_years)
        return float(val.value(s).total)

    base = total()
    shocked = {k: t.shocked(shock) for k, t in model.tables.items()}
    weaker = {k: t.shocked(-shock) for k, t in model.tables.items()}
    bp = round(shift * 10_000)
    pct = round(shock * 100)
    items = [
        Sensitivity(
            "Tasa técnica real",
            f"+{bp} pb",
            f"−{bp} pb",
            total(r=rate + shift),
            total(r=rate - shift),
            base,
        ),
        Sensitivity(
            "Mortalidad (q_x)",
            f"q_x +{pct} %",
            f"q_x −{pct} %, longevidad",
            total(tables=weaker),
            total(tables=shocked),
            base,
        ),
        Sensitivity(
            "Diferencial SMMLV − IPC",
            f"−{d_pp:g} pp",
            f"+{d_pp:g} pp",
            total(spread_pp=-d_pp),
            total(spread_pp=d_pp),
            base,
        ),
    ]
    return sensitivities_frame(items)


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
    print("\n== stochastic (Monte Carlo)")
    table = stochastic_table(run_stochastic(model))
    cols = ["run", "n_paths", "mean_pct_base", "var_pct_base", "tvar_pct_base", "capital_pct_base"]
    print(table[cols].round(2).to_string(index=False))
    print("\n== sensitivities (tornado)")
    sens = run_sensitivities(model)
    print(
        sens[["driver", "low_label", "low_pct", "high_label", "high_pct"]]
        .round(2)
        .to_string(index=False)
    )
    con.close()


if __name__ == "__main__":
    main()
