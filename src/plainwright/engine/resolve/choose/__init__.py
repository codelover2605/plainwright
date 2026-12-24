"""Choose the one candidate an instruction means, asking a model only when code cannot.

chooser.py         CandidateChooser: the decision, with the code shortcuts
candidate_view.py  gives every group and candidate a short id
renderer.py        writes the view as YAML for the model
offer.py           what was shown, and the one check of an answer against it
pick.py            Pick (an answer) and CandidatePicker (what answers)
selection.py       Selection: the outcome
llm_picker/        the picker that asks a model
"""

from plainwright.engine.resolve.choose.candidate_view import CandidateView
from plainwright.engine.resolve.choose.chooser import CandidateChooser
from plainwright.engine.resolve.choose.llm_picker import LlmCandidatePicker
from plainwright.engine.resolve.choose.memory import PickMemory
from plainwright.engine.resolve.choose.offer import Offer
from plainwright.engine.resolve.choose.pick import CandidatePicker, Pick
from plainwright.engine.resolve.choose.renderer import YamlViewRenderer
from plainwright.engine.resolve.choose.selection import Selection

__all__ = [
    "CandidateChooser",
    "CandidatePicker",
    "CandidateView",
    "LlmCandidatePicker",
    "Offer",
    "Pick",
    "PickMemory",
    "Selection",
    "YamlViewRenderer",
]
