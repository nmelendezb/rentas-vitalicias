"""Figures for the report. Every figure built on the synthetic portfolio says so on its face.

Style: thin marks, recessive grid, text in neutral inks, categorical colors in a fixed order
(validated for colour-vision deficiency), values labelled directly where they matter.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from rentas.config import ROOT

FIG_DIR = ROOT / "reports" / "figures"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894"]  # blue, orange, aqua (fixed order)
ILLUSTRATIVE_NOTE = "Cartera ILUSTRATIVA (sintética). Mortalidad RV08 e histórico SMMLV/IPC reales."


def _style() -> None:
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.edgecolor": GRID,
            "axes.labelcolor": TEXT_2,
            "axes.titlecolor": TEXT,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": TEXT_2,
            "ytick.color": TEXT_2,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.axisbelow": True,
            "legend.frameon": False,
            "figure.dpi": 110,
            "savefig.dpi": 150,
            "savefig.bbox": "tight",
        }
    )


def _finish(fig: plt.Figure, path: Path, note: str | None = ILLUSTRATIVE_NOTE) -> Path:
    if note:
        fig.text(0.01, -0.02, note, ha="left", va="top", fontsize=8, color=TEXT_2)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
    return path


def es_num(x: float, decimals: int = 1) -> str:
    """Spanish number format: thousands with '.', decimals with ','."""
    text = f"{x:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _es_axis(ax: plt.Axes, axis: str = "x", decimals: int = 0) -> None:
    fmt = mpl.ticker.FuncFormatter(lambda v, _: es_num(v, decimals))
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(fmt)


def billions(x: float) -> str:
    """Format COP in billions (miles de millones): 1.2e12 -> '1.200'."""
    return f"{x / 1e9:,.0f}".replace(",", ".")


def plot_deterministic(results: pd.DataFrame, path: Path = FIG_DIR / "indexacion_determinista.png"):
    """Increase of the reserve over the base per spread scenario, split by origin."""
    _style()
    df = results[results["spread_pp"] > 0].sort_values("spread_pp")
    base_total = float((results["reserve_cop"] - results["increase_cop"]).iloc[0])
    to_pct = 100.0 / base_total
    fig, ax = plt.subplots(figsize=(8, 4.2))
    y = np.arange(len(df))
    minimum = df["increase_minimum_cop"].to_numpy() * to_pct
    floor = df["increase_floor_cop"].to_numpy() * to_pct
    h = 0.5
    ax.barh(y, minimum, height=h, color=SERIES[0], label="Pólizas en 1 SMMLV hoy")
    ax.barh(
        y,
        floor,
        left=minimum,
        height=h,
        color=SERIES[1],
        edgecolor="white",
        linewidth=2,
        label="Pólizas > 1 SMMLV alcanzadas por el piso",
    )
    for yi, total, cop in zip(y, minimum + floor, df["increase_cop"], strict=True):
        ax.text(
            total + 0.2,
            yi,
            f"+{es_num(total)} %  ({billions(cop)} mil M COP)",
            va="center",
            fontsize=9,
            color=TEXT,
        )
    ax.set_yticks(y, df["label"])
    ax.invert_yaxis()
    ax.set_xlabel("Aumento de la reserva frente a la base (%)")
    ax.set_xlim(0, (minimum + floor).max() * 1.45)
    ax.grid(axis="y", visible=False)
    _es_axis(ax, "x", 1)
    ax.set_title("Reserva adicional si el SMMLV crece más que el IPC", pad=28)
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0, 1.0),
        ncol=2,
        fontsize=9,
        handlelength=1.2,
        borderaxespad=0.3,
    )
    return _finish(fig, path)
