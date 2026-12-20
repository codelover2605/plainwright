"""Write a CandidateView as text for the model."""

from __future__ import annotations

import json
from typing import Protocol

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose.candidate_view import CandidateView
from plainwright.engine.resolve.find import Candidate, CandidateGroup


class ViewRenderer(Protocol):
    """Anything that can turn an instruction and its candidates into prompt text.

    The format is deliberately swappable, so a different layout can be compared on real token
    counts and answers.
    """

    def render(self, instruction: Instruction, view: CandidateView) -> str:
        """Return the text sent to the model."""
        ...


class _Bare(str):
    """A word the framework chose (an id, a role), written without quotation marks."""


class YamlViewRenderer:
    """YAML in three parts: the sentence, the parsed task, and the candidates by region.

    ```
    instruction: "click the Save button within Login"
    task:
      action: click
      target: {text: "Save", control: "button"}
      scopes:
        - {id: s1, text: "Login"}
    candidates:
      - group: g1
        within:
          - {scope: s1, label: heading, under: ['heading "Applicant Details"']}
        items:
          - {id: c1, role: button, name: "Save"}
    ```

    The target and every scope are Elements, so they share one shape: text, an optional control
    word, and partial when the text is only a fragment. Scopes get ids (s1, s2, in the order
    the author wrote them). A group is one place on the page: its ``within`` lines name the
    scope regions it sits in by id, innermost first, with the labelled regions around each, and
    its ``items`` are the candidates there. That is how a candidate is tied back to what the
    author asked for.

    Every element is one flow-style line. Anything the author or the page wrote is a quoted
    string, so a label such as `Yes: please` cannot break the structure.
    """

    def render(self, instruction: Instruction, view: CandidateView) -> str:
        """Write the instruction, the task, then each group of candidates."""
        scope_ids = self._scope_ids(instruction)
        lines = []
        if instruction.source:
            lines.append(f"instruction: {self._scalar(instruction.source)}")
        lines.append("task:")
        lines.append(f"  action: {instruction.action}")
        lines.append(f"  target: {self._element(instruction.target)}")
        if instruction.value is not None:
            lines.append(f"  value: {self._scalar(instruction.value)}")
        if instruction.scopes:
            lines.append("  scopes:")
            for scope, scope_id in zip(instruction.scopes, scope_ids, strict=True):
                lines.append(f"    - {self._element(scope, scope_id)}")
        lines.append("candidates:")
        for group in view.groups:
            lines.append(f"  - group: {view.group_id_of(group)}")
            lines.append("    within:")
            lines.extend(self._within(group, view, instruction, scope_ids))
            lines.append("    items:")
            for candidate in group.candidates:
                lines.append(f"      - {self._flow(self._candidate_fields(candidate, view))}")
        return "\n".join(lines)

    @staticmethod
    def _scope_ids(instruction: Instruction) -> list[_Bare]:
        """s1, s2, ... for the author's scopes, in the order they were written."""
        return [_Bare(f"s{number}") for number in range(1, len(instruction.scopes) + 1)]

    def _element(self, element: Element, element_id: _Bare | None = None) -> str:
        """One Element as a flow mapping: an optional id, its text, control word and partial."""
        fields: dict[str, object] = {
            "id": element_id,
            "text": element.text,
            "control": element.control,
            "partial": element.partial,
        }
        return self._flow(self._without_empty(fields))

    def _within(
        self,
        group: CandidateGroup,
        view: CandidateView,
        instruction: Instruction,
        scope_ids: list[_Bare],
    ) -> list[str]:
        """One line per scope region of a group, innermost first.

        Each line names the scope by id, how the page labels the region, and the labelled
        regions around it, so two regions with the same name can be told apart.
        """
        lines: list[str] = []
        used: set[int] = set()
        for position, entry in enumerate(group.scopes):
            for index, scope in enumerate(instruction.scopes):
                if index not in used and scope.text == entry.wording:
                    used.add(index)
                    fields: dict[str, object] = {
                        "scope": scope_ids[index],
                        "label": _Bare(entry.label_kind),
                        "under": view.region_surroundings(group, position),
                    }
                    lines.append(f"      - {self._flow(self._without_empty(fields))}")
                    break
        return lines

    def _candidate_fields(self, candidate: Candidate, view: CandidateView) -> dict[str, object]:
        """The fields of one candidate, leaving out any that are empty.

        The text is shown only when there is no name, so the same words are not sent twice.
        """
        node = candidate.node
        fields: dict[str, object] = {
            "id": _Bare(view.id_of(candidate)),
            "role": _Bare(node.role),
            "name": node.name,
            "text": None if node.name else node.label,
            "clickable": node.is_clickable,
            "states": {_Bare(key): value for key, value in node.states.items()},
            "under": view.surroundings(candidate),
        }
        return self._without_empty(fields)

    @staticmethod
    def _without_empty(fields: dict[str, object]) -> dict[str, object]:
        """Drop None, False and empty values, which only cost tokens."""
        return {key: value for key, value in fields.items() if value not in (None, False, [], {})}

    def _flow(self, value: object) -> str:
        """Write a mapping or a list on one line, such as ``{id: c1, role: button}``."""
        if isinstance(value, dict):
            pairs = ", ".join(f"{key}: {self._flow(item)}" for key, item in value.items())
            return "{" + pairs + "}"
        if isinstance(value, list):
            return "[" + ", ".join(self._flow(item) for item in value) + "]"
        return self._scalar(value)

    @staticmethod
    def _scalar(value: object) -> str:
        """A single value: bare for framework words, quoted for what the page or author wrote."""
        if isinstance(value, _Bare):
            return str(value)
        if isinstance(value, bool):
            return "true" if value else "false"
        if value is None:
            return "null"
        if isinstance(value, str):
            return json.dumps(value, ensure_ascii=False)
        return str(value)
