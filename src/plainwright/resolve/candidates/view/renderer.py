"""Write a CandidateView as text for the model."""

from __future__ import annotations

import json
from typing import Protocol

from plainwright.instruction import Instruction
from plainwright.resolve.candidates.match import Candidate
from plainwright.resolve.candidates.view.candidate_view import CandidateView


class ViewRenderer(Protocol):
    """Anything that can turn an instruction and its candidates into prompt text.

    The format is deliberately swappable: compact JSON today, and a plainer outline later if
    real token counts say it is worth it.
    """

    def render(self, instruction: Instruction, view: CandidateView) -> str:
        """Return the text sent to the model."""
        ...


class JsonViewRenderer:
    """Compact JSON, one object per line: the task, then each group and its candidates."""

    def render(self, instruction: Instruction, view: CandidateView) -> str:
        """Write the task line, then for each group its scopes followed by its candidates."""
        task = {
            "action": instruction.action,
            "target": instruction.target.text,
            "control": instruction.target.control,
            "scopes": [scope.text for scope in instruction.scopes],
            "value": instruction.value,
        }
        lines = [self._dump({"task": self._without_empty(task)})]
        for group in view.groups:
            scopes = [{"label": s.wording, "kind": s.label_kind} for s in group.scopes]
            lines.append(self._dump({"in": scopes}))
            for candidate in group.candidates:
                lines.append("  " + self._dump(self._candidate_fields(candidate, view)))
        return "\n".join(lines)

    def _candidate_fields(self, candidate: Candidate, view: CandidateView) -> dict[str, object]:
        """The fields of one candidate, leaving out any that are empty.

        The text is shown only when there is no name, so the same words are not sent twice.
        """
        node = candidate.node
        fields: dict[str, object] = {
            "id": view.id_of(candidate),
            "role": node.role,
            "name": node.name,
            "text": None if node.name else node.label,
            "clickable": node.is_clickable,
            "states": node.states,
            "under": view.surroundings(candidate),
        }
        return self._without_empty(fields)

    @staticmethod
    def _without_empty(fields: dict[str, object]) -> dict[str, object]:
        """Drop None, False and empty values, which only cost tokens."""
        return {key: value for key, value in fields.items() if value not in (None, False, [], {})}

    @staticmethod
    def _dump(value: object) -> str:
        """Compact JSON that keeps non-ASCII characters readable."""
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
