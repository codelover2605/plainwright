"""Narrow a snapshot to the elements an instruction could mean. Code only, no model.

narrower.py  Narrower: match the target, then check the scopes around it
targets.py   TargetFinder: what the target could mean
scopes.py    ScopeFinder: the regions the scopes name
text.py      TextMatcher: how a label matches the author's words
markers.py   ScopeMarkers: what labels a region of the page
models.py    the results: Candidate, CandidateGroup, NarrowResult
"""

from plainwright.engine.resolve.find.markers import ARIA_ROLES, ScopeMarker, ScopeMarkers
from plainwright.engine.resolve.find.models import (
    Candidate,
    CandidateGroup,
    NarrowResult,
    ScopeEntry,
)
from plainwright.engine.resolve.find.narrower import Narrower
from plainwright.engine.resolve.find.text import TextMatcher, Tier

__all__ = [
    "ARIA_ROLES",
    "Candidate",
    "CandidateGroup",
    "NarrowResult",
    "Narrower",
    "ScopeEntry",
    "ScopeMarker",
    "ScopeMarkers",
    "TextMatcher",
    "Tier",
]
