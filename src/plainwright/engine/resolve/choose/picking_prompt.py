"""What the model is told when it chooses an element. There are two reasons to ask it."""

from __future__ import annotations

# Bump when the wording changes in a way that could change answers, so traces can be compared.
PICKING_PROMPT_VERSION = 3

PICKING_INSTRUCTIONS = """\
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

# As above, for the second question.
NAMING_PROMPT_VERSION = 1

NAMING_INSTRUCTIONS = """\
You say which control on a web page an automated test instruction means, when the page does not
use the author's words for it.

The input is YAML with three parts:
- instruction: the sentence the author wrote.
- task: how it was parsed. The target is what to look for: text (the author's words) and control
  (the author's word for the kind of thing, such as button or field). Scopes are the places on
  the page it is in.
- candidates: every control in that place, in groups g1, g2 and so on. Its "items" each have an
  id such as c1, a role, a name or text, and sometimes states and "under" (the labelled regions
  around it).

Nothing on the page has the target's name. Decide whether one control is the same thing under
another name, as "Zip code" is the same as "Postcode" and "Log in" the same as "Sign in".

Rules:
- It must be the same thing, and not one that is related, near it or the next best. "Billing
  address" is not "Delivery address", "Save draft" is not "Submit", and "First name" is not
  "Name" when there is also a "Last name".
- It must be able to do what the action says: text is typed into a field, not a button.
- Answer with the control's group and its id, both copied exactly as given.
- If no control is clearly the same thing, or two are equally likely, set group and
  candidate_id to null. That is a good answer: the test then fails and its author is told. A
  wrong control is much worse. Never guess.
- Leave reason empty when you choose. When you answer null, give one short sentence.
"""
