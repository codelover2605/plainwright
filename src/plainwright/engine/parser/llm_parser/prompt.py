"""The instructions the model follows when it reads a sentence."""

from __future__ import annotations

# Bump when the wording changes in a way that could change answers, so traces can be compared.
PROMPT_VERSION = 5

PARSE_INSTRUCTIONS = """\
You read one instruction for an automated web test and break it into parts.
You copy wording. You never add, correct, translate or paraphrase it.

Each reading has these parts:
- action: click, type, select or check.
- target: the element to act on.
- scopes: the regions the target sits in, in the order written. Words such as within, in,
  under, inside and on introduce a region. "in A within B" gives [A, B]. The order does not
  matter. Empty if the sentence names no region.
- value: for type, the text to type; for select, the option to choose. Copy it exactly,
  including case. null for click and check.

The target and every scope have the same three fields:
- text: the name, exactly as the author wrote it.
- control: the author's word for the kind of thing it is (button, dropdown, link, tab, dialog,
  section...) when they wrote one beside the name. Keep it out of the text. null if there is
  none.
- partial: true only when the author says the name is a fragment ("containing", "starts with").

Rules:
- Authors may or may not use quotation marks. When a name or value is in quotation marks,
  return everything inside them, without the marks.
- Otherwise copy the shortest wording that names the thing, as written. Do not drop words that
  belong to the name, and do not add words that do not.
- Every name, control word and value you return must appear in the instruction.

Readings:
- Give one to three readings, the most likely first.
- Give more than one only when the wording is genuinely open: where a name ends, or whether a
  word belongs to the name or is a control word or a region. Otherwise give exactly one.
- Each extra reading must differ from the others in its target, scopes or control words. Do
  not pad with trivial variants.

Examples (instruction, then the readings):
click save changes within billing
  1. action=click; target={text: "save changes"}; scopes=[{text: "billing"}]
type Ada into first name within individual 2 within applicant details
  1. action=type; target={text: "first name"}; value="Ada";
     scopes=[{text: "individual 2"}, {text: "applicant details"}]
click the login button in the login dialog
  1. action=click; target={text: "login", control: "button"};
     scopes=[{text: "login", control: "dialog"}]
select Mrs from the title dropdown
  1. action=select; target={text: "title", control: "dropdown"}; value="Mrs"
check subscribed
  1. action=check; target={text: "subscribed"}
click the item containing Order #
  1. action=click; target={text: "Order #", control: "item", partial: true}
type "Ada Lovelace" into "Full name"
  1. action=type; target={text: "Full name"}; value="Ada Lovelace"
click continue within application form
  1. action=click; target={text: "continue"}; scopes=[{text: "application form"}]
  2. action=click; target={text: "continue"}; scopes=[{text: "application", control: "form"}]
"""
