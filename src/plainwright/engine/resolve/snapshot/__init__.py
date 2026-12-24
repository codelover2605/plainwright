"""Capture the page and parse it into a tree.

capture.py  SnapshotCapturer: snapshot the page until it stops changing
parser.py   SnapshotParser: snapshot text into nodes
node.py     Node: one element
tree.py     SnapshotTree: all the nodes of one snapshot
"""

from plainwright.engine.resolve.snapshot.capture import CapturedSnapshot, SnapshotCapturer
from plainwright.engine.resolve.snapshot.node import Node
from plainwright.engine.resolve.snapshot.parser import SnapshotParser
from plainwright.engine.resolve.snapshot.tree import SnapshotTree

__all__ = ["CapturedSnapshot", "Node", "SnapshotCapturer", "SnapshotParser", "SnapshotTree"]
