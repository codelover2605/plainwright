"""The words for kinds of thing, such as "button" and "dialog", and what each one implies.

This is the one place to add a kind.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Kind:
    """What one kind word tells the program.

    Pages are not always well marked up, so a kind only rules out what clearly is something
    else: a heading is not a button, but a clickable ``div`` may be.
    """

    # The roles an element must have to be this kind. Empty when the page cannot be checked,
    # as with "message" or "field".
    roles: tuple[str, ...] = ()
    # Other roles that will do when clicking or typing, since a link often looks like a button.
    stand_ins: tuple[str, ...] = ()
    # The roles of a region of this kind, as in "within the Login dialog". Empty when unchecked.
    region_roles: tuple[str, ...] = ()
    # True when it holds other things, so an unknown word before it names which one.
    holds_others: bool = False

    @classmethod
    def named(cls, control: str | None) -> Kind | None:
        """The first kind in the author's control word that can be checked, or None."""
        for word in (control or "").casefold().split():
            # "drop-down" and "check-box" are the same words as "dropdown" and "checkbox".
            kind = KINDS.get(word.replace("-", ""))
            if kind and (kind.roles or kind.region_roles):
                return kind
        return None

    def fits(self, role: str, is_clickable: bool, *, acting: bool) -> bool:
        """True when an element of this role can be the kind of thing the author named."""
        if not self.roles or role in self.roles:
            return True
        if role == "generic" and is_clickable:
            return True
        return acting and role in self.stand_ins

    def fits_region(self, role: str) -> bool:
        """True when a region of this role can be the kind the author named.

        A plain block is always allowed, because many dialogs and tables are built from one.
        """
        return not self.region_roles or role in self.region_roles or role == "generic"


# Only these words may be a control word.
KINDS: dict[str, Kind] = {
    "alert": Kind(),
    "area": Kind(holds_others=True),
    "banner": Kind(),
    "box": Kind(),
    "button": Kind(roles=("button",), stand_ins=("link", "tab", "menuitem")),
    "card": Kind(holds_others=True),
    "checkbox": Kind(roles=("checkbox",), stand_ins=("switch", "button")),
    "column": Kind(),
    "combobox": Kind(),
    "control": Kind(),
    "dialog": Kind(
        roles=(
            "dialog",
            "alertdialog",
        ),
        region_roles=(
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
    "link": Kind(roles=("link",), stand_ins=("button",)),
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
        region_roles=(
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
        region_roles=(
            "dialog",
            "alertdialog",
            "menu",
            "listbox",
            "tooltip",
        ),
        holds_others=True,
    ),
    "radio": Kind(roles=("radio",), stand_ins=("button", "option")),
    "row": Kind(roles=("row",), region_roles=("row",), holds_others=True),
    "screen": Kind(),
    "section": Kind(holds_others=True),
    "slider": Kind(),
    "spinner": Kind(),
    "switch": Kind(roles=("switch",), stand_ins=("checkbox", "button")),
    "tab": Kind(
        roles=("tab",), stand_ins=("link", "button"), region_roles=("tabpanel",), holds_others=True
    ),
    "table": Kind(
        roles=(
            "table",
            "grid",
        ),
        region_roles=(
            "table",
            "grid",
            "treegrid",
        ),
        holds_others=True,
    ),
    "textbox": Kind(),
    "tile": Kind(holds_others=True),
    "toggle": Kind(),
    "tooltip": Kind(),
    "window": Kind(holds_others=True),
}
