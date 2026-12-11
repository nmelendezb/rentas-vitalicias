"""Build and execute ``notebooks/01_resumen.ipynb`` (narrative and charts only).

All the logic lives in ``src/rentas``; the notebook only calls it. Run with
``make notebook``.
"""

from __future__ import annotations

from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "01_resumen.ipynb"

md = nbformat.v4.new_markdown_cell
code = nbformat.v4.new_code_cell

CELLS = [
    md(
        "# Rentas vitalicias y riesgo de indexación al salario mínimo\n\n"
        "Resumen ejecutable del análisis. La lógica vive en `src/rentas/`; este notebook solo "
        "llama esas funciones y muestra resultados.\n\n"
        "> **Cartera ILUSTRATIVA.** La cartera de 5.000 pólizas es sintética. La tabla de "
        "mortalidad (RV08) y el histórico SMMLV/IPC son reales. Ver `data/raw/SOURCES.md`."
    ),
    code(
        "import pandas as pd\n"
        "from IPython.display import Image, display\n\n"
        "from rentas import db, plots\n"
        "from rentas.config import value\n"
        "from rentas.indexation import load_history\n"
        "from rentas.pipeline import (\n"
        "    build_model, run_deterministic, run_sensitivities, run_stochastic, stochastic_table,\n"
        ")\n\n"
        "pd.set_option('display.float_format', lambda x: f'{x:,.2f}')\n"
        "model = build_model(':memory:')"
    ),
    md("## 1. Cartera y reserva base"),
    code("db.query(model.con, 'portfolio_by_pension_band')"),
    code("db.query(model.con, 'reserves_summary', ['base'])"),
    md(
        "Las mesadas de 1 SMMLV son el 55 % de las pólizas y un tercio de la reserva. "
        "Con el SMMLV creciendo al ritmo del IPC (escenario base), la reserva es de unos "
        "2,6 billones de pesos."
    ),
    md("## 2. Escenarios determinísticos del diferencial SMMLV − IPC"),
    code(
        "det = run_deterministic(model)\n"
        "det[['label', 'increase_pct', 'share_from_minimum', 'share_from_floor']]"
    ),
    code("display(Image(plots.plot_deterministic(det)))"),
    md("## 3. Monte Carlo"),
    code(
        "runs = run_stochastic(model)\n"
        "stochastic_table(runs)[['label', 'mean_pct_base', 'var_pct_base', 'tvar_pct_base',\n"
        "                       'capital_pct_base']]"
    ),
    code("display(Image(plots.plot_shortfall_distribution(runs)))"),
    code(
        "history = load_history(value(model.assumptions, 'indexation.history_path'))\n"
        "display(Image(plots.plot_spread_fan(history, runs[0])))"
    ),
    md("## 4. Sensibilidades"),
    code(
        "sens = run_sensitivities(model)\n"
        "display(Image(plots.plot_tornado(sens)))\n"
        "sens[['driver', 'low_label', 'low_pct', 'high_label', 'high_pct']]"
    ),
]


def main() -> None:
    nb = nbformat.v4.new_notebook(cells=CELLS)
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    NotebookClient(
        nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}
    ).execute()
    NOTEBOOK.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, NOTEBOOK)
    print(f"wrote {NOTEBOOK.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
