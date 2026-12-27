"""What ``CandidateFinder`` returns."""

from __future__ import annotations

from dataclasses import dataclass, field

from plainwright.engine.resolve.find.text_matcher import Tier
from plainwright.engine.resolve.snapshot import Node


@dataclass(frozen=True)
class Candidate:
    """A node that could be what the target means."""

    # The matching node.
    node: Node
    # How tightly its label matched the target.
    tier: Tier
    # True when it really is the kind of thing the author named, and not just something that will
    # do. Also true when they named no kind.
    is_named_kind: bool = True


@dataclass(frozen=True)
class ScopeEntry:
    """One author scope, resolved to a region of the page."""

    # Where the region sits among the scopes: 1 is the innermost, 2 the next one out, and so on.
    # It follows the page, not the order the author wrote the scopes in.
    position: int
    # The words the author wrote for this scope.
    wording: str
    # The node carrying those words (a heading, a named element, a legend or a caption).
    label_node: Node
    # The node whose subtree the scope covers.
    region_node: Node
    # How the label node labels the region: "self", "heading", "legend" or "caption".
    label_kind: str


@dataclass(frozen=True)
class CandidateGroup:
    """Candidates that share the same chain of scope regions."""

    # The resolved scopes, inner first. Empty when the instruction had no scope.
    scopes: tuple[ScopeEntry, ...]
    # The candidates in this group, best first.
    candidates: tuple[Candidate, ...]


@dataclass
class FoundCandidates:
    """Everything one instruction could mean, or why there is nothing."""

    # Candidates grouped by the scope regions they sit in, in page order.
    groups: list[CandidateGroup] = field(default_factory=list)
    # One line per decision, such as "[dropped] <button 'Save'> is not inside every scope".
    # It explains an empty or surprising result.
    trace: list[str] = field(default_factory=list)
    # What was not found when there are no groups, such as "the target 'Save'", "the scope
    # 'Login'" or "'Save' inside 'Login'". Empty when something was found.
    missing: str = ""
    # When nothing was found: the nearest labels on the page, for the error message.
    suggestions: list[str] = field(default_factory=list)

    @property
    def candidates(self) -> list[Candidate]:
        """Every candidate from every group."""
        found: list[Candidate] = []
        for group in self.groups:
            found.extend(group.candidates)
        return found

    def trace_text(self) -> str:
        """The trace as plain text, one line per decision."""
        return "\n".join(self.trace)
