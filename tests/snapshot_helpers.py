"""Shared helpers for tests that read saved snapshots."""

from __future__ import annotations

from pathlib import Path

from plainwright.engine.resolve.snapshot import Node, SnapshotParser, SnapshotTree

FIXTURES = Path(__file__).parent / "fixtures"


def load_tree(name: str) -> SnapshotTree:
    """Parse tests/fixtures/snapshots/<name>.txt, captured from tests/fixtures/pages/<name>.html."""
    return SnapshotParser().parse((FIXTURES / "snapshots" / f"{name}.txt").read_text("utf-8"))


def find_all(tree: SnapshotTree, role: str, label: str | None = None) -> list[Node]:
    """Every node with this role (and label, when given), in document order."""
    return [n for n in tree.nodes if n.role == role and (label is None or n.label == label)]


def find(tree: SnapshotTree, role: str, label: str | None = None) -> Node:
    """The single node with this role and label. Fails loudly when there are none or several."""
    matches = find_all(tree, role, label)
    assert len(matches) == 1, f"expected one {role} {label!r}, found {len(matches)}"
    return matches[0]
