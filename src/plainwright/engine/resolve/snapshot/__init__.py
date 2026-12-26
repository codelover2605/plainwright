"""Capture the page and parse it into a tree.

snapshot_capturer.py  SnapshotCapturer: snapshot the page until it stops changing
snapshot_parser.py    SnapshotParser: snapshot text into nodes
snapshot_tree.py      SnapshotTree: all the nodes of one snapshot
node.py               Node: one element
"""

from plainwright.engine.resolve.snapshot.node import Node
from plainwright.engine.resolve.snapshot.snapshot_capturer import CapturedSnapshot, SnapshotCapturer
from plainwright.engine.resolve.snapshot.snapshot_parser import SnapshotParser
from plainwright.engine.resolve.snapshot.snapshot_tree import SnapshotTree

__all__ = ["CapturedSnapshot", "Node", "SnapshotCapturer", "SnapshotParser", "SnapshotTree"]
