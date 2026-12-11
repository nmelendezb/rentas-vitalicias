"""Every assumption must carry value, unit and source."""

from __future__ import annotations

from pathlib import Path

import pytest

from rentas.config import iter_assumptions, load_assumptions, value


def test_all_assumptions_documented() -> None:
    tree = load_assumptions()
    leaves = iter_assumptions(tree)
    assert leaves
    for name, leaf in leaves:
        assert str(leaf["unit"]).strip(), name
        assert str(leaf["source"]).strip(), name


def test_value_lookup() -> None:
    tree = load_assumptions()
    assert value(tree, "mortality.table") == "RV08"
    assert value(tree, "mortality.fractional_age") == "UDD"


def test_missing_source_rejected(tmp_path: Path) -> None:
    path = tmp_path / "a.yaml"
    path.write_text("group:\n  x:\n    value: 1\n    unit: pct\n", encoding="utf-8")
    with pytest.raises(ValueError, match="source"):
        load_assumptions(path)


def test_non_leaf_lookup_rejected() -> None:
    with pytest.raises(KeyError):
        value(load_assumptions(), "mortality")
