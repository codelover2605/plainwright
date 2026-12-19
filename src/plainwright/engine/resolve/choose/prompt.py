"""The instructions the model follows when choosing between candidates."""

from __future__ import annotations

# Bump when the wording changes in a way that could change answers, so traces can be compared.
PROMPT_VERSION = 1

PICK_INSTRUCTIONS = """\
You choose which element on a web page an automated test instruction refers to.

The input has the instruction as JSON on the first line, then the candidate elements. Candidates
are grouped under an "in" line that lists the page regions (scopes) they sit in. Each candidate
has an id such as c1.

Rules:
- Answer with the id of the one candidate the author means, copied exactly as given.
- Judge by the author's wording against each candidate's role, name, text, state and
  surroundings ("under"). The author's word for a control (dropdown, picklist, tab) may differ
  from the page's role names.
- If two or more candidates are equally plausible, or none fits, set candidate_id to null.
  Never guess.
- reason is one short sentence.
"""
