"""The words for kinds of thing, such as "button" and "dialog", and what each one implies.

This is the one place to add a kind.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Kind:
    """What one kind word tells the program."""

    # The roles an element must have to be this kind. Empty when the page cannot be checked,
    # as with "message" or "field".
    roles: tuple[str, ...] = ()
    # True when it holds other things, so an unknown word before it names which one.
    holds_others: bool = False


# Only these words may be a control word.
KINDS: dict[str, Kind] = {
    "alert": Kind(),
    "area": Kind(holds_others=True),
    "banner": Kind(),
    "box": Kind(),
    "button": Kind(roles=("button",)),
    "card": Kind(holds_others=True),
    "checkbox": Kind(roles=("checkbox",)),
    "column": Kind(),
    "combobox": Kind(),
    "control": Kind(),
    "dialog": Kind(
        roles=(
            "dialog",
            "alertdialog",
        ),
        holds_others=True,
    ),
    "down": Kind(),
    "drop": Kind(),
    "dropdown": Kind(),
    "element": Kind(),
    "field": Kind(),
    "form": Kind(holds_others=True),
    "group": Kind(holds_others=True),
    "heading": Kind(roles=("heading",)),
    "icon": Kind(),
    "image": Kind(),
    "input": Kind(),
    "item": Kind(),
    "label": Kind(),
    "link": Kind(roles=("link",)),
    "list": Kind(holds_others=True),
    "listbox": Kind(),
    "menu": Kind(holds_others=True),
    "menuitem": Kind(),
    "message": Kind(),
    "modal": Kind(
        roles=(
            "dialog",
            "alertdialog",
        ),
        holds_others=True,
    ),
    "notification": Kind(),
    "option": Kind(),
    "page": Kind(roles=("heading",)),
    "panel": Kind(holds_others=True),
    "picklist": Kind(),
    "popup": Kind(
        roles=(
            "dialog",
            "alertdialog",
        ),
        holds_others=True,
    ),
    "radio": Kind(roles=("radio",)),
    "row": Kind(roles=("row",), holds_others=True),
    "screen": Kind(),
    "section": Kind(holds_others=True),
    "slider": Kind(),
    "spinner": Kind(),
    "switch": Kind(roles=("switch",)),
    "tab": Kind(roles=("tab",), holds_others=True),
    "table": Kind(
        roles=(
            "table",
            "grid",
        ),
        holds_others=True,
    ),
    "textbox": Kind(),
    "tile": Kind(holds_others=True),
    "toggle": Kind(),
    "tooltip": Kind(),
    "window": Kind(holds_others=True),
}
