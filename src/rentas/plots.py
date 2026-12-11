"""Figures for the report. Every figure built on the synthetic portfolio says so on its face.

Style: thin marks, recessive grid, text in neutral inks, categorical colors in a fixed order
(validated for colour-vision deficiency), values labelled directly where they matter.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from rentas.config import ROOT

if TYPE_CHECKING:
    from rentas.pipeline import StochasticRun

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
    """Spanish tick labels; with ``decimals=0`` ticks are forced onto integers."""
    target = ax.xaxis if axis == "x" else ax.yaxis
    if decimals == 0:
        target.set_major_locator(mpl.ticker.MaxNLocator(integer=True))
    target.set_major_formatter(mpl.ticker.FuncFormatter(lambda v, _: es_num(v, decimals)))


def billions(x: float) -> str:
    """Format COP in billions (miles de millones): 1.2e12 -> '1.200'."""
    return f"{x / 1e9:,.0f}".replace(",", ".")


def plot_deterministic(
    results: pd.DataFrame, path: Path = FIG_DIR / "indexacion_determinista.png"
) -> Path:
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


def plot_shortfall_distribution(
    runs: Sequence[StochasticRun], path: Path = FIG_DIR / "insuficiencia_montecarlo.png"
) -> Path:
    """Histogram of the simulated shortfall (% of base reserve) with mean and VaR markers."""
    _style()
    fig, ax = plt.subplots(figsize=(8, 4.4))
    all_pct = np.concatenate([r.shortfall_cop / r.base_total * 100 for r in runs])
    bins = np.linspace(all_pct.min(), all_pct.max(), 80)
    for color, r in zip(SERIES, runs, strict=False):
        pct = r.shortfall_cop / r.base_total * 100
        ax.hist(
            pct, bins=bins, color=color, alpha=0.6, label=r.label, edgecolor="white", linewidth=0.3
        )
    top = ax.get_ylim()[1]
    # Each run gets its own label heights so markers of different runs never collide.
    heights = ((0.97, 0.80), (0.60, 0.43))
    for color, r, (h_mean, h_var) in zip(SERIES, runs, heights, strict=False):
        sm = r.summary
        for x, name, ls, h in (
            (sm.mean, "media", ":", h_mean),
            (sm.var, "VaR 99,5 %", "--", h_var),
        ):
            xp = x / r.base_total * 100
            ax.axvline(xp, color=color, linestyle=ls, linewidth=1.5)
            ax.text(
                xp,
                top * h,
                f" {name}: {es_num(xp)} %",
                color=TEXT,
                fontsize=8,
                va="top",
                ha="left",
                backgroundcolor=(1, 1, 1, 0.75),
            )
    ax.set_xlabel("Insuficiencia de la reserva base (% de la reserva base)")
    ax.set_ylabel("Trayectorias")
    _es_axis(ax, "x", 0)
    ax.grid(axis="x", visible=False)
    n = runs[0].summary.n_paths
    ax.set_title(
        f"Distribución de la insuficiencia de reserva ({es_num(n, 0)} trayectorias)", pad=28
    )
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9, borderaxespad=0.3)
    return _finish(fig, path)


def plot_spread_fan(
    history: pd.DataFrame,
    run: StochasticRun,
    path: Path = FIG_DIR / "diferencial_trayectorias.png",
    first_year: int = 2027,
    n_years: int = 30,
) -> Path:
    """Historical spread and simulated percentile bands for the next ``n_years``."""
    _style()
    fig, ax = plt.subplots(figsize=(8, 4.2))
    years = np.arange(first_year, first_year + n_years)
    paths = run.spread_pp[:, :n_years]
    for lo, hi, alpha in ((5, 95, 0.18), (25, 75, 0.35)):
        ax.fill_between(
            years,
            np.percentile(paths, lo, axis=0),
            np.percentile(paths, hi, axis=0),
            color=SERIES[0],
            alpha=alpha,
            linewidth=0,
            label=f"Simulado: percentiles {lo}-{hi}",
        )
    ax.plot(years, np.median(paths, axis=0), color=SERIES[0], linewidth=2, label="Mediana simulada")
    ax.plot(
        history["anio"],
        history["spread_pp"],
        color=TEXT,
        linewidth=2,
        marker="o",
        markersize=4,
        label="Histórico (SMMLV t − IPC t−1)",
    )
    last = history.iloc[-1]
    ax.annotate(
        f"{int(last['anio'])}: +{es_num(last['spread_pp'])} pp\n(provisional)",
        xy=(last["anio"], last["spread_pp"]),
        xytext=(8, -4),
        textcoords="offset points",
        fontsize=8,
        color=TEXT,
        va="top",
    )
    ax.axhline(0, color=TEXT_2, linewidth=0.8)
    ax.set_ylabel("Diferencial SMMLV − IPC (pp)")
    _es_axis(ax, "y", 0)
    ax.set_title("Diferencial histórico y simulado (AR(1) calibrado 2004-2025)", pad=40)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=8, borderaxespad=0.3)
    return _finish(
        fig,
        path,
        note="Histórico real: DANE (IPC) y Actualícese (SMMLV). "
        "Proyección: modelo AR(1) propio, no es un pronóstico oficial.",
    )


def plot_tornado(sens: pd.DataFrame, path: Path = FIG_DIR / "tornado_sensibilidades.png") -> Path:
    """Tornado of the total reserve: each assumption moved down and up, others at base."""
    _style()
    df = sens.reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    y = np.arange(len(df))
    h = 0.5
    lowers = np.minimum(df["low_pct"], df["high_pct"])
    uppers = np.maximum(df["low_pct"], df["high_pct"])
    ax.barh(y, lowers, height=h, color=SERIES[0], label="Escenario que reduce la reserva")
    ax.barh(y, uppers, height=h, color=SERIES[1], label="Escenario que aumenta la reserva")
    for i, row in df.iterrows():
        pairs = sorted([(row["low_pct"], row["low_label"]), (row["high_pct"], row["high_label"])])
        (lo, lo_label), (hi, hi_label) = pairs
        ax.text(
            lo - 0.3,
            i,
            f"{es_num(lo).replace('-', '−')} %  ({lo_label})",
            ha="right",
            va="center",
            fontsize=8.5,
            color=TEXT,
        )
        ax.text(
            hi + 0.3,
            i,
            f"+{es_num(hi)} %  ({hi_label})",
            ha="left",
            va="center",
            fontsize=8.5,
            color=TEXT,
        )
    ax.axvline(0, color=TEXT, linewidth=1)
    ax.set_yticks(y, df["driver"])
    ax.invert_yaxis()
    span = float(np.abs(df[["low_pct", "high_pct"]]).to_numpy().max())
    ax.set_xlim(-span * 2.1, span * 2.1)
    ax.set_xlabel("Cambio de la reserva total frente a la base (%)")
    _es_axis(ax, "x", 0)
    ax.grid(axis="y", visible=False)
    base = float(df["base_cop"].iloc[0])
    ax.set_title(f"Sensibilidad de la reserva base ({es_num(base / 1e12, 2)} billones COP)", pad=28)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9, borderaxespad=0.3)
    return _finish(fig, path)
