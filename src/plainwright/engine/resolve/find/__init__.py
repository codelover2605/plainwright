"""Find the elements an instruction could mean. Code only, no model.

candidate_finder.py  CandidateFinder: match the target, then check the scopes around it. Start here
target_finder.py     TargetFinder: what the target could mean
scope_finder.py      ScopeFinder: the regions the scopes name
scope_markers.py     ScopeMarkers: what labels a region of the page
text_matcher.py      TextMatcher: how a label matches the author's words
whole_name.py        WholeName: puts back a word that the model left out of a name
candidate.py         the results: Candidate, CandidateGroup, FoundCandidates
"""

from plainwright.engine.resolve.find.candidate import (
    Candidate,
    CandidateGroup,
    FoundCandidates,
    ScopeEntry,
)
from plainwright.engine.resolve.find.candidate_finder import CandidateFinder
from plainwright.engine.resolve.find.scope_markers import ARIA_ROLES, ScopeMarker, ScopeMarkers
from plainwright.engine.resolve.find.text_matcher import TextMatcher, Tier
from plainwright.engine.resolve.find.whole_name import WholeName

__all__ = [
    "ARIA_ROLES",
    "Candidate",
    "CandidateFinder",
    "CandidateGroup",
    "FoundCandidates",
    "ScopeEntry",
    "ScopeMarker",
    "ScopeMarkers",
    "TextMatcher",
    "Tier",
    "WholeName",
]
