"""The Act executor.

act.py        Act and ActResult: find the element a sentence means, then act on it
performer.py  ActionPerformer: click, type, select and check
"""

from plainwright.engine.executors.act.act import Act, ActResult
from plainwright.engine.executors.act.performer import ActionPerformer

__all__ = ["Act", "ActResult", "ActionPerformer"]
