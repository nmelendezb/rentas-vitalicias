"""Regenerate every figure in ``reports/figures`` and summary table in ``reports/tables``."""

from __future__ import annotations

from rentas import plots
from rentas.config import ROOT, value
from rentas.indexation import load_history
from rentas.pipeline import (
    build_model,
    run_deterministic,
    run_sensitivities,
    run_stochastic,
    stochastic_table,
)

TABLE_DIR = ROOT / "reports" / "tables"


def main() -> None:
    model = build_model()
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    deterministic = run_deterministic(model)
    deterministic.to_csv(TABLE_DIR / "indexacion_determinista.csv", index=False)
    runs = run_stochastic(model)
    stochastic_table(runs).to_csv(TABLE_DIR / "riesgo_estocastico.csv", index=False)
    sens = run_sensitivities(model)
    sens.to_csv(TABLE_DIR / "sensibilidades.csv", index=False)
    history = load_history(value(model.assumptions, "indexation.history_path"))
    written = [
        plots.plot_deterministic(deterministic),
        plots.plot_shortfall_distribution(runs),
        plots.plot_spread_fan(history, runs[0]),
        plots.plot_tornado(sens),
    ]
    model.con.close()
    for path in written:
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
