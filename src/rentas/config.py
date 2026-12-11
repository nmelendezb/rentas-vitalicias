"""Load model assumptions from ``config/assumptions.yaml``.

Every leaf assumption is a mapping with ``value``, ``unit`` and ``source`` keys, so a
reader can always see where a number comes from.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
ASSUMPTIONS_PATH = ROOT / "config" / "assumptions.yaml"
REQUIRED_KEYS = frozenset({"value", "unit", "source"})


def _is_leaf(node: Any) -> bool:
    return isinstance(node, dict) and "value" in node


def iter_assumptions(tree: dict[str, Any], prefix: str = "") -> list[tuple[str, dict[str, Any]]]:
    """Flatten the assumption tree into ``(dotted.name, leaf)`` pairs."""
    out: list[tuple[str, dict[str, Any]]] = []
    for key, node in tree.items():
        name = f"{prefix}{key}"
        if _is_leaf(node):
            out.append((name, node))
        elif isinstance(node, dict):
            out.extend(iter_assumptions(node, prefix=f"{name}."))
        else:
            raise ValueError(f"Assumption '{name}' must be a mapping with value/unit/source")
    return out


def load_assumptions(path: Path = ASSUMPTIONS_PATH) -> dict[str, Any]:
    """Read the YAML file and check that every assumption has value, unit and source."""
    with path.open(encoding="utf-8") as fh:
        tree = yaml.safe_load(fh) or {}
    for name, leaf in iter_assumptions(tree):
        missing = REQUIRED_KEYS - leaf.keys()
        if missing:
            raise ValueError(f"Assumption '{name}' is missing {sorted(missing)}")
    return tree


def value(tree: dict[str, Any], dotted: str) -> Any:
    """Return the ``value`` of an assumption given its dotted name, e.g. ``"mortality.table"``."""
    node: Any = tree
    for part in dotted.split("."):
        node = node[part]
    if not _is_leaf(node):
        raise KeyError(f"'{dotted}' is not a leaf assumption")
    return node["value"]
