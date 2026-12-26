"""The words for kinds of thing, such as "button" and "dialog", and what each one implies.

Only kinds the page can be checked for are here. An author may use any other word, such as
"message" or "tile": it rules nothing out, and is shown to the model that picks among matches.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Kind:
    """What one kind word tells the program.

    Pages are not always well marked up, so a kind only rules out what clearly is something
    else: a heading is not a button, but a clickable ``div`` may be.
    """

    # The roles an element must have to be this kind.
    roles: tuple[str, ...] = ()
    # Other roles that will do when clicking or typing, since a link often looks like a button.
    stand_ins: tuple[str, ...] = ()
    # The roles of a region of this kind, as in "within the Login dialog". Empty when unchecked.
    region_roles: tuple[str, ...] = ()

    @classmethod
    def named(cls, control: str | None) -> Kind | None:
        """The first kind in the author's control word that can be checked, or None."""
        for word in (control or "").casefold().split():
            # "drop-down" and "check-box" are the same words as "dropdown" and "checkbox".
            kind = KINDS.get(word.replace("-", ""))
            if kind:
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


# What a page may call a dialog.
_DIALOGS = ("dialog", "alertdialog")

# Each checkable kind word, with what it implies.
KINDS: dict[str, Kind] = {
    "button": Kind(roles=("button",), stand_ins=("link", "tab", "menuitem")),
    "checkbox": Kind(roles=("checkbox",), stand_ins=("switch", "button")),
    "dialog": Kind(roles=_DIALOGS, region_roles=_DIALOGS),
    "heading": Kind(roles=("heading",)),
    "link": Kind(roles=("link",), stand_ins=("button",)),
    "modal": Kind(roles=_DIALOGS, region_roles=_DIALOGS),
    "page": Kind(roles=("heading",)),
    "popup": Kind(roles=_DIALOGS, region_roles=(*_DIALOGS, "menu", "listbox", "tooltip")),
    "radio": Kind(roles=("radio",), stand_ins=("button", "option")),
    "row": Kind(roles=("row",), region_roles=("row",)),
    "switch": Kind(roles=("switch",), stand_ins=("checkbox", "button")),
    "tab": Kind(roles=("tab",), stand_ins=("link", "button"), region_roles=("tabpanel",)),
    "table": Kind(roles=("table", "grid"), region_roles=("table", "grid", "treegrid")),
}
