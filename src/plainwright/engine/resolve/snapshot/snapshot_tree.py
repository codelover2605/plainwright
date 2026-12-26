"""A parsed snapshot."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.resolve.snapshot.node import Node


@dataclass
class SnapshotTree:
    """All the nodes of one snapshot."""

    # A synthetic node with role "root" that holds the top-level lines.
    root: Node
    # Every node except the root, in document order.
    nodes: list[Node]
