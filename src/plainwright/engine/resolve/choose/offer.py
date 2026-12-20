"""What the picker was offered, and the one place that checks its answer against it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Offer:
    """The groups and candidates shown to the picker, by id.

    Both the picker and the chooser check an answer with ``problem_with``, so the rules are
    written once. Neither the group nor the candidate is trusted over the other: a candidate
    that is not in the group named with it is a problem, never a guess.
    """

    # Each group id, such as "g1", with the ids of the candidates in it, such as ["c1", "c2"].
    groups: Mapping[str, list[str]]

    def problem_with(self, group_id: str | None, candidate_id: str) -> str | None:
        """Why this answer cannot be used, or None when it is a group and a candidate in it."""
        if group_id is None:
            return f"Also give the group of {candidate_id!r}, one of: {', '.join(self.groups)}."
        if group_id not in self.groups:
            return f"{group_id!r} is not a group. Answer with one of: {', '.join(self.groups)}."
        members = self.groups[group_id]
        if candidate_id not in members:
            return (
                f"{candidate_id!r} is not in group {group_id}. "
                f"Group {group_id} has: {', '.join(members)}."
            )
        return None
