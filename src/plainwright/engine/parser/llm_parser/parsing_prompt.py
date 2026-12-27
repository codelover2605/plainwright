"""The instructions the model follows when it reads a sentence."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from plainwright.engine.parser.llm_parser.examples import (
    ACT_EXAMPLES,
    CONDITION_EXAMPLES,
    EXTRACT_EXAMPLES,
    Example,
)
from plainwright.engine.parser.verbs import ACTS, CONDITIONS, READS, Verb


class PromptWriter:
    """Writes the prompt for one kind of sentence. The three differ only in what is passed in."""

    # What the model is asked to do.
    _TASK = """\
You read one sentence from an automated web test. {purpose}
Authors write freely. Work out what they mean, however they word it, then break the sentence
into parts. You copy wording: never add, correct, translate or paraphrase it.

"""

    # How to choose the verb. The list of verbs goes in the middle.
    _CHOOSE = """\
action: choose the one that leaves the page as the author wants it, or that says what they want
to be true. Judge by the result, never by the word: authors seldom use the names below, and any
wording that comes to the same thing is supported.
{verbs}
  unsupported: none of these does all of what is asked
Answer unsupported only when something the author asked for would be left out or done differently,
never because a word is unfamiliar or informal. Then target is null, and the reason tells the
author what to change. These are unsupported:
- anything this list does not do
- more than one element or option at once, such as "all", "both" or "everything"
- more than one step, or a step that depends on an "if"
- picking by position ("2nd", "last") or by neighbour ("next to", "beside"), unless it is part of a name.
  For position, the reason says to leave the word out and pass index=, which counts from 1 (-1
  is the last)
- a sentence that does not name the element it needs, such as "click it"
{advice}
"""

    # How names, words and readings work, the same for every kind of sentence.
    _PARTS = """\
The other parts:
- target: the element the sentence is about.{others}
- scopes: the regions the target sits in, in the order written: "in A within B" gives [A, B].
  The page or the screen itself is not a region. Empty if none is named.
- value: only for {valued}.
  Copy it exactly, including case. A placeholder such as {{name}} keeps its braces.
- asked_by: the words that told you which action to choose.
- ignored: every word that is in none of the other parts. List the small ones too, such as
  "the" and "within", each once.

Every word of the sentence must be in one of the parts, so that nothing is lost by accident.

Every element, scopes included, has the same three fields:
- text: the name, exactly as the author wrote it.
- control: the author's word for the kind of thing it is (button, field, bar, message, spinner,
  dialog, row...) when they wrote one beside the name. The page shows the name without it: a
  field is labelled "Email", not "Email field". Keep it out of the text, with any word that joins
  the two: in "the row for X" or "the dialog called X" the text is X. null if there is none.
- partial: true only when the author says the name is a fragment ("containing", "starts with").

Names:
- Authors may or may not use quotation marks. When a name or value is in quotation marks, copy
  everything inside them, without the marks.
- Otherwise copy the shortest wording that names the thing. Do not drop words that belong to the
  name, and do not add words that do not: words about how or when to act are ignored.
- A word such as "your", "my" or "all" beside a name is part of it, because the page shows it too:
  in "Your orders is displayed" the name is "Your orders".

Readings:
- Give exactly one, unless it is genuinely open where a name ends, or whether a word belongs to
  the name, is a control word or is a region. Then give up to three, the most likely first.
- Each must differ from the others in its target, scopes or control words.

Examples (the sentence, then its readings; null and empty parts are left out):

"""

    # The second element, described only where a verb has one.
    _DESTINATION = """
- destination: only for {moving}: the element it is dropped on. The scopes are the target's."""

    @classmethod
    def write(
        cls, purpose: str, verbs: Mapping[str, Verb], advice: str, examples: Sequence[Example]
    ) -> str:
        """The whole prompt."""
        meanings = "\n".join(f"  {name}: {verb.meaning}" for name, verb in verbs.items())
        valued = ", ".join(name for name, verb in verbs.items() if verb.takes_value)
        pagewide = ", ".join(name for name, verb in verbs.items() if verb.target == "none")
        moving = ", ".join(name for name, verb in verbs.items() if verb.takes_destination)
        others = f"\n  null for {pagewide}, which are done to the whole page." if pagewide else ""
        others += cls._DESTINATION.format(moving=moving) if moving else ""
        return (
            cls._TASK.format(purpose=purpose)
            + cls._CHOOSE.format(verbs=meanings, advice=advice)
            + cls._PARTS.format(
                others=others,
                valued=valued or "actions that take one, which is none here",
            )
            + "\n\n".join(example.render() for example in examples)
            + "\n"
        )


# Bump when the wording, the verbs or the examples change in a way that could change answers, so
# token use and saved readings can be compared.
ACT_PROMPT_VERSION = 13
CONDITION_PROMPT_VERSION = 9
EXTRACT_PROMPT_VERSION = 8

ACT_INSTRUCTIONS = PromptWriter.write(
    "It says what to do on the page.",
    ACTS,
    """
When the page would settle it but the sentence does not:
- "set X to Y" is type, unless a word such as option or dropdown says X is a list.
- When the verb may be part of a button's name ("delete Account", "cancel Order"), click, and
  keep the verb in the name. Never click the thing that would be deleted or cancelled.
- Submitting a form or going somewhere is a click on what is named.
- "select X in Y" is select, with Y the target and X the value, even when X is called an option.
- When the sentence says what to press, the action is on that, and the words about its purpose are
  ignored: "close the menu by pressing Done" clicks Done.
- When it only says to close or dismiss something, and not what to press, answer unsupported.
  Never click the thing that would be closed.
- "press" with the name of a key is press. With the name of a button or link it is click. Its
  target is only an element the key is pressed in, never one it is meant to close or open.
- type replaces what a field holds, and append adds to it. "add X to Y", where Y is a field, is
  append.
- navigate needs a web address. "go to Settings" is a click on Settings.
- "scroll to X" is scroll_to, unless X is the top, bottom or end of the page, which is scroll.
  Only words about scrolling or bringing into view ask for it: "jump to X" is a click on X.
- Doing something more than once ("twice", "3 times") is unsupported, apart from a double click.
  "again" on its own asks for it once, and is ignored.
- The browser's own tabs, windows and alerts are unsupported, as in "switch to the new tab" or
  "accept the alert". "switch to the Reports tab" names a tab on the page, and is a click.
- "refresh the page" is reload. Refreshing one part of the page is a click, if a button is named,
  and otherwise unsupported.
""",
    ACT_EXAMPLES,
)

CONDITION_INSTRUCTIONS = PromptWriter.write(
    "It says what should be true of the page.",
    CONDITIONS,
    """\
- a comparison such as "more than", "at least", "!=" or ">", or a count
- how a text starts or ends
- how something looks, such as its colour

When a sentence could mean two of them:
- The target is what is looked at, and the value is what it should or should not say, in
  whichever order they are written: in "Paid is the value of Status" the target is Status.
- When it only says that some text is shown or gone, that text is the target. So it is when the page
  or the screen itself says, shows or reads the text: that is visible, and the page is no target.
- "available" means enabled. "unavailable" and "not available" mean disabled.
- "there is no X in Y" is not_contains, because X may be only part of what Y says. With no Y, X
  is hidden.
- Something in progress that is done, finished or stopped, such as loading, is hidden. The word for
  it is the target, and names it well enough: in "Syncing is over" the target is Syncing.
- "is", "shows", "reads" and "says" with a value mean has_value, which is stricter than contains.
- A value that changes to, becomes or turns into Y is has_value: the check is repeated until it is
  true.
- Work out double negatives: "no longer disabled" is enabled.
""",
    CONDITION_EXAMPLES,
)

EXTRACT_INSTRUCTIONS = PromptWriter.write(
    "It asks for a value on the page.", READS, "", EXTRACT_EXAMPLES
)
