"""How one entry is written in a cache file."""

from __future__ import annotations

from typing import Any

import yaml

from plainwright.engine.cache.cache_entry import CacheEntry, SavedChoice


class EntryLayout:
    """Two lines for most entries, one under the other, so that they are easy to compare.

    ```
    - act: type {name} into the First Name field
      means: type "{name}" in field "First Name"
    ```

    ``or`` holds any later readings, ``found as`` the page's own name for the target when it is
    not the author's, and ``choices`` the elements chosen among several matches.
    """

    def text(self, entry: CacheEntry) -> str:
        """The entry as YAML."""
        best, *others = entry.means
        item: dict[str, Any] = {entry.kind: entry.sentence, "means": best}
        if others:
            item["or"] = self._one_or_list(others)
        if entry.found_as:
            item["found as"] = self._one_or_list(list(entry.found_as))
        if entry.choices:
            item["choices"] = [
                {"page": page, "element": choice.element, "candidate": choice.candidate}
                for page, choice in sorted(entry.choices.items())
            ]
        # Never wrapped: a sentence on two lines is harder to compare with its meaning.
        return yaml.dump(
            [item], Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=float("inf")
        )

    def entry(self, item: dict[str, Any]) -> CacheEntry:
        """The entry that this YAML item holds. Raises ``KeyError``, ``TypeError`` or ``ValueError``."""
        kinds = [kind for kind in CacheEntry.KINDS if kind in item]
        if len(kinds) != 1:
            raise ValueError(f"an entry needs one of {', '.join(CacheEntry.KINDS)}")
        sentence = item[kinds[0]]
        means = (item["means"], *self._as_list(item.get("or")))
        found_as = tuple(self._as_list(item.get("found as")))
        for line in (sentence, *means, *found_as):
            if not isinstance(line, str):
                raise TypeError(f"{line!r} is not text")
        return CacheEntry(
            kind=kinds[0],
            sentence=sentence,
            means=means,
            found_as=found_as,
            choices={
                choice["page"]: SavedChoice(choice["candidate"], choice["element"])
                for choice in item.get("choices", [])
            },
        )

    @staticmethod
    def _one_or_list(lines: list[str]) -> str | list[str]:
        """A single line as it is, and several as a list."""
        return lines[0] if len(lines) == 1 else lines

    @staticmethod
    def _as_list(value: str | list[str] | None) -> list[str]:
        """What ``_one_or_list`` was given."""
        if value is None:
            return []
        return [value] if isinstance(value, str) else value


class _Dumper(yaml.SafeDumper):
    """Writes ``"'Save' is displayed"`` where YAML would write ``'''Save'' is displayed'``."""

    def represent_text(self, text: str) -> yaml.Node:
        """Double quotation marks where they save doubling the single ones."""
        style = '"' if text.startswith("'") and '"' not in text and "\\" not in text else None
        return self.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_Dumper.add_representer(str, _Dumper.represent_text)
