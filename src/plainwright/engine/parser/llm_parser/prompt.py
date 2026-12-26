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
action: choose the one whose meaning is what the author wants. No particular word is needed.
{verbs}
  unsupported: none of these does all of what is asked
Never settle for the nearest one. If any part of the request would be lost, answer unsupported,
with target null and a reason that tells the author what to change. That includes:
- anything this list does not do, such as hovering, dragging or pressing a key
- more than one element or option at once, such as "all", "both" or "everything"
- more than one step, or a step that depends on an "if"
- picking by position ("2nd", "last") or by neighbour ("next to"), unless it is part of a name.
  For position, the reason says to leave the word out and pass index=, which counts from 1 (-1
  is the last)
- a sentence that names no element, such as "click it"
{advice}
"""

    # How names, words and readings work, the same for every kind of sentence.
    _PARTS = """\
The other parts:
- target: the element the sentence is about.
- scopes: the regions the target sits in, in the order written: "in A within B" gives [A, B].
  The page or the screen itself is not a region. Empty if none is named.
- value: only for {valued}.
  Copy it exactly, including case. A placeholder such as {{name}} keeps its braces.
- asked_by: the words that told you which action to choose.
- ignored: every word that is in none of the other parts. List the small ones too, such as
  "the" and "within", each once.

Every word of the sentence must be in one of the parts, so that nothing is lost by accident.

The target and every scope have the same three fields:
- text: the name, exactly as the author wrote it.
- control: the author's word for the kind of thing it is (button, dropdown, link, dialog, row...)
  when they wrote one beside the name. Keep it out of the text, with any word that joins the
  two: in "the row for X" or "the dialog called X" the text is X. null if there is none.
- partial: true only when the author says the name is a fragment ("containing", "starts with").

Names:
- Authors may or may not use quotation marks. When a name or value is in quotation marks, copy
  everything inside them, without the marks.
- Otherwise copy the shortest wording that names the thing. Do not drop words that belong to the
  name, and do not add words that do not: words about how or when to act are ignored.

Readings:
- Give exactly one, unless it is genuinely open where a name ends, or whether a word belongs to
  the name, is a control word or is a region. Then give up to three, the most likely first.
- Each must differ from the others in its target, scopes or control words.

Examples (the sentence, then its readings; null and empty parts are left out):

"""

    @classmethod
    def write(
        cls, purpose: str, verbs: Mapping[str, Verb], advice: str, examples: Sequence[Example]
    ) -> str:
        """The whole prompt."""
        meanings = "\n".join(f"  {name}: {verb.meaning}" for name, verb in verbs.items())
        valued = ", ".join(name for name, verb in verbs.items() if verb.takes_value)
        return (
            cls._TASK.format(purpose=purpose)
            + cls._CHOOSE.format(verbs=meanings, advice=advice)
            + cls._PARTS.format(valued=valued or "actions that take one, which is none here")
            + "\n\n".join(example.render() for example in examples)
            + "\n"
        )


# Bump when the wording, the verbs or the examples change in a way that could change answers, so
# token use and saved readings can be compared.
PROMPT_VERSION = 8
CONDITION_PROMPT_VERSION = 4
EXTRACT_PROMPT_VERSION = 3

PARSE_INSTRUCTIONS = PromptWriter.write(
    "It says what to do on the page.",
    ACTS,
    """
When the page would settle it but the sentence does not:
- "set X to Y" is type, unless a word such as option or dropdown says X is a list.
- When the verb may be part of a button's name ("delete Account", "cancel Order"), click, and
  keep the verb in the name. Never click the thing that would be deleted or cancelled.
- Closing or dismissing something is unsupported, unless the sentence names the button that does
  it. Never click the thing that would be closed.
- Adding to what a field already holds is unsupported, because type replaces it.
""",
    ACT_EXAMPLES,
)

CONDITION_INSTRUCTIONS = PromptWriter.write(
    "It says what should be true of the page.",
    CONDITIONS,
    """\
- a comparison such as "more than", "at least", "!=" or ">", or a count

When a sentence could mean two of them:
- When it only says that some text is shown or gone, that text is the target.
- "available" means enabled. "unavailable" and "not available" mean disabled.
- "there is no X in Y" is not_contains, because X may be only part of what Y says. With no Y, X
  is hidden.
- Something in progress that is done, finished or stopped, such as loading, is hidden.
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
