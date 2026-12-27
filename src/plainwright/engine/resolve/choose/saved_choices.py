"""The interface to what is kept from earlier runs about the page."""

from __future__ import annotations

from typing import Protocol

from plainwright.engine.parser import Element


class SavedChoices(Protocol):
    """Which element was chosen the last time the model was shown the same thing.

    ``shown`` is the whole text of the view. If anything in it differs, it is another choice.
    """

    def recall(self, shown: str) -> str | None:
        """The id chosen for exactly this view, or None."""
        ...

    def may_ask(self) -> bool:
        """True when the model may be asked about a view that is not saved."""
        ...

    def keep(self, shown: str, candidate: str, element: str) -> None:
        """Note a choice to be saved if the step passes. ``element`` describes it to a person."""
        ...

    def may_ask_for_name(self) -> bool:
        """True when the model may be asked what the page calls a target it cannot find."""
        ...

    def keep_name(self, name: Element) -> None:
        """Note the page's name for the target, such as ``field "Postal code"``."""
        ...
