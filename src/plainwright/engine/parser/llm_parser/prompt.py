"""The instructions the model follows when it reads a sentence."""

from __future__ import annotations

# Bump when the wording changes in a way that could change answers, so traces can be compared.
PROMPT_VERSION = 6

# How names, control words and readings work, the same for every kind of sentence.
_SHARED_RULES = """\
The target and every scope have the same three fields:
- text: the name, exactly as the author wrote it.
- control: the author's word for the kind of thing it is (button, dropdown, link, tab, dialog,
  section, message, page...) when they wrote one beside the name. Keep it out of the text. null if there is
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

"""

PARSE_INSTRUCTIONS = (
    """\
You read one instruction for an automated web test and break it into parts.
You copy wording. You never add, correct, translate or paraphrase it.

Each reading has these parts:
- action: click, type, select, check, uncheck (untick, turn off) or clear (empty a field).
- target: the element to act on.
- scopes: the regions the target sits in, in the order written. Words such as within, in,
  under, inside and on introduce a region. "in A within B" gives [A, B]. The order does not
  matter. Empty if the sentence names no region.
- value: for type, the text to type; for select, the option to choose. Copy it exactly,
  including case. null for every other action.

"""
    + _SHARED_RULES
    + """\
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
)

# Bump when the condition prompt changes.
CONDITION_PROMPT_VERSION = 2

CONDITION_INSTRUCTIONS = (
    """\
You read one sentence from an automated web test that says what should be true on the page,
and break it into parts. You copy wording. You never add, correct, translate or paraphrase it.

Each reading has these parts:
- action: the condition. One of:
    visible    something is shown, appears or is displayed
    hidden     something is gone, disappears, is not shown
    enabled    a control can be used
    disabled   a control cannot be used
    checked    a checkbox, radio button or switch is on
    unchecked  it is off
    has_value  the element's value or text is exactly the expected one
    contains   the expected text is part of the element's value or text
    not_has_value  the value or text is something other than the given one
    not_contains   the given text is not part of the value or text
    empty      a field has nothing in it
    not_empty  a field has something in it
- target: the element the condition is about. When the sentence only says that some text is
  shown or gone, that text is the target.
- scopes: the regions the target sits in. Words such as within, in, under, inside and on
  introduce a region. Empty if the sentence names no region.
- value: for has_value, not_has_value, contains and not_contains, the text given. null for every
  other condition.

"""
    + _SHARED_RULES
    + """\
Examples (sentence, then the readings):
the Save button is disabled
  1. action=disabled; target={text: "Save", control: "button"}
"Username is required" is displayed
  1. action=visible; target={text: "Username is required"}
the loading message has disappeared
  1. action=hidden; target={text: "loading", control: "message"}
First Name within Individual 2 is Ada
  1. action=has_value; target={text: "First Name"}; scopes=[{text: "Individual 2"}]; value="Ada"
the Notes field contains urgent
  1. action=contains; target={text: "Notes", control: "field"}; value="urgent"
Remember me is ticked
  1. action=checked; target={text: "Remember me"}
"""
)

# Bump when the extract prompt changes.
EXTRACT_PROMPT_VERSION = 1

EXTRACT_INSTRUCTIONS = (
    """\
You read one sentence from an automated web test that asks for a value on the page, and break
it into parts. You copy wording. You never add, correct, translate or paraphrase it.

Each reading has these parts:
- action: always read.
- target: the element whose value or text is wanted.
- scopes: the regions the target sits in. Words such as within, in, under, inside and on
  introduce a region. Empty if the sentence names no region.
- value: always null.

"""
    + _SHARED_RULES
    + """\
Examples (sentence, then the readings):
get the First Name within Individual 1
  1. action=read; target={text: "First Name"}; scopes=[{text: "Individual 1"}]
read the value of the Sort by dropdown
  1. action=read; target={text: "Sort by", control: "dropdown"}
"""
)
