"""Regenerate every figure in ``reports/figures`` and summary table in ``reports/tables``."""

from __future__ import annotations

from rentas import plots
from rentas.config import ROOT
from rentas.pipeline import build_model, run_deterministic

TABLE_DIR = ROOT / "reports" / "tables"


def main() -> None:
    model = build_model()
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    deterministic = run_deterministic(model)
    deterministic.to_csv(TABLE_DIR / "indexacion_determinista.csv", index=False)
    written = [plots.plot_deterministic(deterministic)]
    model.con.close()
    for path in written:
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
