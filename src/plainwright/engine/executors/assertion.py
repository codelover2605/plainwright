"""The Assert executor: fail the test unless something is true of the page.

The module is called ``assertion`` because ``assert`` is a Python keyword.
"""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.executors.conditions import (
    ConditionExecutor,
    ConditionResult,
)
from plainwright.errors import AssertionFailedError


@dataclass(frozen=True, kw_only=True)
class AssertResult(ConditionResult):
    """What an assert step confirmed."""


class Assert(ConditionExecutor[AssertResult]):
    """Runs one assert step: ``First Name within Individual 2 is Ada``.

    A false condition is looked at again for a few seconds before it fails, because a page
    often updates a moment after the action before it.
    """

    result_type = AssertResult

    def _failure(self, sentence: str, seconds: float, actual: str) -> AssertionFailedError:
        """The condition is not true of the page."""
        return AssertionFailedError(sentence, actual)
