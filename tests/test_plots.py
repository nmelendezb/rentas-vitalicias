"""Smoke tests: every report figure renders and carries the illustrative-data note."""

from __future__ import annotations

from pathlib import Path

import pytest

from rentas import plots
from rentas.config import value
from rentas.indexation import load_history
from rentas.pipeline import (
    Model,
    build_model,
    run_deterministic,
    run_sensitivities,
    run_stochastic,
)


@pytest.fixture(scope="module")
def model() -> Model:
    m = build_model(":memory:")
    yield m
    m.con.close()


def _is_png(path: Path) -> bool:
    return path.exists() and path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_all_figures_render(model: Model, tmp_path: Path) -> None:
    runs = run_stochastic(model, n_paths=300)
    history = load_history(value(model.assumptions, "indexation.history_path"))
    written = [
        plots.plot_deterministic(run_deterministic(model), tmp_path / "a.png"),
        plots.plot_shortfall_distribution(runs, tmp_path / "b.png"),
        plots.plot_spread_fan(history, runs[0], tmp_path / "c.png"),
        plots.plot_tornado(run_sensitivities(model), tmp_path / "d.png"),
    ]
    assert all(_is_png(p) for p in written)


def test_illustrative_label_is_explicit() -> None:
    assert "ILUSTRATIVA" in plots.ILLUSTRATIVE_NOTE


@pytest.mark.parametrize(
    ("x", "decimals", "expected"),
    [(1234.5, 1, "1.234,5"), (3.768, 1, "3,8"), (-9.0, 1, "-9,0"), (10000, 0, "10.000")],
)
def test_spanish_number_format(x: float, decimals: int, expected: str) -> None:
    assert plots.es_num(x, decimals) == expected


def test_billions_format() -> None:
    assert plots.billions(204_103_500_000) == "204"
