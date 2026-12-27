"""Finds steps that never ran."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Coroutine
from typing import Any

from plainwright.plainwright import Plainwright


class AwaitChecker:
    """Notes each step a test writes, to tell whether it was run.

    ``ui.expect("Saved is displayed")`` without ``await`` does nothing, and Python only warns. The
    test would pass without having checked anything.
    """

    # The methods of Plainwright that must be awaited.
    _STEPS = ("act", "wait", "expect", "extract")

    # Each step written so far, as the author would recognise it.
    _written: list[tuple[str, Coroutine[Any, Any, Any]]]

    def __init__(self, ui: Plainwright) -> None:
        """Watch the steps of ``ui`` from now on."""
        self._written = []
        for name in self._STEPS:
            setattr(ui, name, self._watched(name, getattr(ui, name)))

    def never_run(self) -> list[str]:
        """The steps that were written but not awaited, in order."""
        missed = [
            (text, step)
            for text, step in self._written
            if inspect.getcoroutinestate(step) == inspect.CORO_CREATED
        ]
        for _, step in missed:
            # Python would warn about it as well.
            step.close()
        return [text for text, _ in missed]

    def _watched(
        self, name: str, method: Callable[..., Coroutine[Any, Any, Any]]
    ) -> Callable[..., Coroutine[Any, Any, Any]]:
        """The same method, noting each call."""

        def step(sentence: str, **options: Any) -> Coroutine[Any, Any, Any]:
            """Write the step down and hand it back to be awaited."""
            coroutine = method(sentence, **options)
            self._written.append((f"ui.{name}({sentence!r})", coroutine))
            return coroutine

        return step
