"""The line that says what a sentence means can be read back exactly."""

import pytest

from plainwright.engine.parser import VERBS, Element, Instruction
from plainwright.engine.parser.llm_parser.meaning_reader import MeaningReader

# Names that look like the words around them, or like the end of a name.
AWKWARD = ['Say "hi"', "to", 'A" within "B', "C:\\temp", "Total: £5", "in\nout", "{name}", "名前"]


def as_instruction(line: str) -> Instruction:
    """The line, read back."""
    parts = MeaningReader(line).instruction()
    ending = parts.get("destination")
    return Instruction(
        action=parts["action"],
        target=parts["target"] and Element(**parts["target"]),
        scopes=tuple(Element(**scope) for scope in parts["scopes"]),
        value=parts.get("value"),
        destination=ending and Element(**ending),
    )


@pytest.mark.parametrize("text", ["Save", *AWKWARD])
@pytest.mark.parametrize("action", VERBS)
def test_every_verb_comes_back(action: str, text: str) -> None:
    """With as many parts as the verb can have."""
    verb = VERBS[action]
    value = text if verb.takes_value else None
    whole_page = Instruction(action, None, value=value)
    plain = Instruction(action, Element(text), value=value)
    full = Instruction(
        action,
        Element(text, control="drop down", partial=True),
        scopes=(Element(text, control="form"), Element("Billing"), Element(text, partial=True)),
        value=value,
        destination=Element(text, control="list") if verb.takes_destination else None,
    )
    for instruction in (whole_page, plain, full):
        assert as_instruction(instruction.described) == instruction


@pytest.mark.parametrize(
    ("instruction", "line"),
    [
        (Instruction("click", Element("Login", "button")), 'click button "Login"'),
        (
            Instruction("type", Element("Name", "field"), (Element("Pay", "form"),), "Ada"),
            'type "Ada" in field "Name" within form "Pay"',
        ),
        (Instruction("not_has_value", Element("Status"), value="Paid"), None),
        (
            Instruction("drag", Element("A"), destination=Element("Done", "list")),
            'drag "A" to list "Done"',
        ),
        (Instruction("scroll", None, value="down"), 'scroll "down"'),
        (Instruction("scroll_to", Element("Terms")), 'scroll to "Terms"'),
        (Instruction("go_back", None), "go back"),
    ],
)
def test_the_line_reads_like_a_sentence(instruction: Instruction, line: str | None) -> None:
    """People review it."""
    assert instruction.described == (line or 'not has value "Paid" in "Status"')


@pytest.mark.parametrize(
    "line",
    [
        "",
        'launch "Save"',
        'clicks "Save"',
        "click Save",
        'click "Save',
        'click "Save" "Cancel"',
        'click "Save" inside "Login"',
        'click button"Save"',
        "type",
        'type "Ada" into "Name"',
        "type 5",
        'click "Save" within ',
    ],
)
def test_a_line_that_is_not_clear_is_refused(line: str) -> None:
    """A slip in a hand edit is an error, and never half understood."""
    with pytest.raises(ValueError, match="expected"):
        MeaningReader(line).instruction()
