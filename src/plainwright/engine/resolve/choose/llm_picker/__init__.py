"""Choose between candidates with a model.

picker.py   LlmCandidatePicker: asks the model for one candidate id and checks the answer
prompt.py   what the model is told
"""

from plainwright.engine.resolve.choose.llm_picker.picker import LlmCandidatePicker

__all__ = ["LlmCandidatePicker"]
