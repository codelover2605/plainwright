"""plainwright: natural-language web automation on top of Playwright."""

from plainwright.engine.executors.act import ActResult
from plainwright.engine.executors.assertion import AssertResult
from plainwright.engine.executors.extract import ExtractResult
from plainwright.engine.executors.wait import WaitResult
from plainwright.plainwright import Plainwright

__version__ = "0.1.0"

__all__ = ["ActResult", "AssertResult", "ExtractResult", "Plainwright", "WaitResult"]
