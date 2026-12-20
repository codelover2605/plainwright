"""Executors: the steps an author can write.

act.py        Act and ActResult: find the element a sentence means, then act on it
performer.py  ActionPerformer: click, type, select and check
"""

from plainwright.engine.act.act import Act, ActResult
from plainwright.engine.act.performer import ActionPerformer

__all__ = ["Act", "ActResult", "ActionPerformer"]
