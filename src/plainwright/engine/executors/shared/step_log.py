"""One line of JSON per step, so a failed run can be understood afterwards."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from plainwright.usage import UsageLedger


class StepLog:
    """Appends what each step did to a JSON Lines file.

    A line holds the sentence, how it was read, what was used or why it failed, how long it
    took and the tokens it spent. Values passed through ``values=`` are never written: the
    sentence and the reading hold only their placeholders.
    """

    # The file to append to.
    _path: Path
    # Where the tokens of each step are read from.
    _ledger: UsageLedger

    def __init__(self, path: Path | str, ledger: UsageLedger) -> None:
        """Write to ``path``, counting tokens from ``ledger``."""
        self._path = Path(path)
        self._ledger = ledger

    def start(self) -> tuple[float, int]:
        """What to pass to ``write`` when the step ends: the time and the calls made so far."""
        return time.monotonic(), len(self._ledger.calls)

    def write(
        self,
        started: tuple[float, int],
        step: str,
        sentence: str,
        result: object | None,
        error: BaseException | None,
        hide: Callable[[str], str] = str,
        *,
        index: int | None = None,
    ) -> None:
        """Append the line for one finished step, passing its text through ``hide``."""
        began, calls_before = started
        calls = self._ledger.calls[calls_before:]
        line: dict[str, Any] = {
            "step": step,
            "sentence": sentence,
            "ok": error is None,
            "seconds": round(time.monotonic() - began, 3),
            "model_calls": len(calls),
            "input_tokens": sum(call.input_tokens for call in calls),
            "output_tokens": sum(call.output_tokens for call in calls),
        }
        if index is not None:
            line["index"] = index
        if result is not None:
            line["result"] = asdict(result)
        if error is not None:
            line["error"] = type(error).__name__
            line["message"] = str(error)
            # Such as where the screenshot is.
            line["notes"] = getattr(error, "__notes__", [])
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(self._hidden(line, hide), ensure_ascii=False, default=str) + "\n")

    def _hidden(self, value: object, hide: Callable[[str], str]) -> object:
        """The same structure with every piece of text passed through ``hide``."""
        if isinstance(value, str):
            return hide(value)
        if isinstance(value, dict):
            return {key: self._hidden(item, hide) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [self._hidden(item, hide) for item in value]
        return value
