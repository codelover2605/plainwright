"""Choose the one candidate an instruction means, asking a model only when code cannot.

candidate_chooser.py     CandidateChooser: the decision, with the code shortcuts. Start here
selection.py             Selection: the outcome
candidate_view.py        CandidateView: gives every group and candidate a short id
yaml_view_renderer.py    YamlViewRenderer: writes the view as YAML for the model
pick.py                  Pick (an answer) and CandidatePicker (what answers)
llm_candidate_picker.py  LlmCandidatePicker: the picker that asks a model
picking_task.py          PickingTask: which of two questions that model is asked
picking_prompt.py        what it is told for each
offer.py                 Offer: what was shown, and the one check of an answer against it
pick_memory.py           PickMemory: a step's earlier answers, so none is asked for twice
saved_choices.py         SavedChoices: answers kept from earlier runs
"""

from plainwright.engine.resolve.choose.candidate_chooser import CandidateChooser
from plainwright.engine.resolve.choose.candidate_view import CandidateView
from plainwright.engine.resolve.choose.llm_candidate_picker import LlmCandidatePicker
from plainwright.engine.resolve.choose.offer import Offer
from plainwright.engine.resolve.choose.pick import CandidatePicker, Pick
from plainwright.engine.resolve.choose.pick_memory import PickMemory
from plainwright.engine.resolve.choose.saved_choices import SavedChoices
from plainwright.engine.resolve.choose.selection import Selection
from plainwright.engine.resolve.choose.yaml_view_renderer import YamlViewRenderer

__all__ = [
    "CandidateChooser",
    "CandidatePicker",
    "CandidateView",
    "LlmCandidatePicker",
    "Offer",
    "Pick",
    "PickMemory",
    "SavedChoices",
    "Selection",
    "YamlViewRenderer",
]
