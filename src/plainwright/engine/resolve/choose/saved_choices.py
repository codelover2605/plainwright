"""The interface to choices kept from earlier runs."""

from __future__ import annotations

from typing import Protocol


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
