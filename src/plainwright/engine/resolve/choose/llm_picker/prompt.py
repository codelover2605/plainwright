"""The instructions the model follows when choosing between candidates."""

from __future__ import annotations

# Bump when the wording changes in a way that could change answers, so traces can be compared.
PROMPT_VERSION = 3

PICK_INSTRUCTIONS = """\
You choose which element on a web page an automated test instruction refers to.

The input is YAML with three parts:
- instruction: the sentence the author wrote.
- task: how it was parsed. The target and every scope have the same shape: text (the author's
  words), control (the author's word for the kind of thing, such as button or dialog), and
  partial when the text is only a fragment. Scopes have ids s1, s2 and so on.
- candidates: the elements that could be the target, in groups g1, g2 and so on. A group is one
  place on the page. Its "within" lists the scope regions it sits in, innermost first: the scope
  id, how the page labels the region, and "under", the labelled regions around that region. Its
  "items" are the candidates in that place, each with an id such as c1, its role, its name or
  text, and sometimes states and "under" (the labelled regions around it).

Rules:
- Answer with the group the author means and the one candidate in it, both copied exactly as
  given. The candidate must be one of that group's items.
- Choose the group from the scopes: use the regions' labels and "under" to tell two regions with
  the same name apart. Choose the candidate from the author's wording against each candidate's
  role, name, text, states and surroundings. The author's word for a control may differ from the
  page's role names.
- If two or more answers are equally plausible, or none fits, set group and candidate_id to
  null. Never guess.
- Leave reason empty when you choose. When you answer null, give one short sentence.
"""
