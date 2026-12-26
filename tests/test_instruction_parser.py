"""The instruction parser: a scripted model reads the sentence, and the checker checks it."""

from __future__ import annotations

import pytest

from llm_helpers import accounted, scripted_model
from plainwright.engine.parser import (
    DraftChecker,
    DraftElement,
    DraftInstruction,
    DraftParseResult,
    Element,
    LlmInstructionParser,
    ParseResult,
)
from plainwright.errors import InstructionError


def draft(
    *,
    action: str = "click",
    target: str = "Save",
    control: str | None = None,
    partial: bool = False,
    scopes: tuple[str | DraftElement, ...] = (),
    value: str | None = None,
) -> DraftInstruction:
    """A draft that clicks "Save", with any field replaced. A scope may be plain text."""
    return DraftInstruction(
        asked_by=[],
        ignored=[],
        action=action,
        target=DraftElement(text=target, control=control, partial=partial),
        scopes=[DraftElement(text=s) if isinstance(s, str) else s for s in scopes],
        value=value,
    )


def check(raw: str, *drafts: DraftInstruction) -> ParseResult:
    """Check these drafts of the sentence, with its leftover words accounted for."""
    readings = [accounted(raw, item.model_dump(exclude={"asked_by", "ignored"})) for item in drafts]
    return DraftChecker().check(raw, DraftParseResult.model_validate({"readings": readings}))


# --- the checker, with no model ----------------------------------------------------------------


def test_a_faithful_draft_becomes_an_instruction() -> None:
    """Names are copied through, and scopes keep the order they were written in."""
    raw = 'Type "Ada" into "First Name" within "Individual 2" within "Applicant Details"'
    instruction = check(
        raw,
        draft(
            action="type",
            target="First Name",
            scopes=("Individual 2", "Applicant Details"),
            value="Ada",
        ),
    ).best
    assert instruction.action == "type"
    assert instruction.target == Element("First Name")
    assert instruction.scopes == (Element("Individual 2"), Element("Applicant Details"))
    assert instruction.value == "Ada"


def test_the_control_word_and_partial_flag_are_carried_on_the_target() -> None:
    """They reach the Element, where the picker and the matcher read them."""
    instruction = check(
        'click the button containing "Order #"',
        draft(target="Order #", control="button", partial=True),
    ).best
    assert instruction.target == Element("Order #", control="button", partial=True)


def test_a_scope_carries_a_control_word_and_partial_flag_too() -> None:
    """A region is an element the author names in the same way."""
    scope = DraftElement(text="Individual", control="section", partial=True)
    instruction = check(
        'Click "Save" within the section containing "Individual"',
        draft(scopes=(scope,)),
    ).best
    assert instruction.scopes == (Element("Individual", control="section", partial=True),)


def test_names_are_compared_ignoring_case_and_spacing() -> None:
    """The page match ignores both, so the checker does too."""
    instruction = check('Click "Save  Changes"', draft(target="save changes")).best
    assert instruction.target.text == "save changes"


def test_an_invented_name_is_rejected() -> None:
    """A label that is not in the sentence is never accepted, even if it looks right."""
    with pytest.raises(InstructionError, match="not wording from the instruction"):
        check('Click "Save"', draft(target="Submit"))


def test_an_invented_scope_is_rejected() -> None:
    """Scopes are held to the same rule as the target."""
    with pytest.raises(InstructionError, match="scope 'Checkout'"):
        check('Click "Save" within "Login"', draft(scopes=("Checkout",)))


def test_an_invented_control_word_is_rejected_on_a_scope() -> None:
    """The control word of a scope must also be wording the author wrote."""
    scope = DraftElement(text="Login", control="dialog")
    with pytest.raises(InstructionError, match="scope's control word 'dialog'"):
        check('Click "Save" within "Login"', draft(scopes=(scope,)))


def test_quotes_left_around_a_name_are_stripped_in_code() -> None:
    """Authors may quote or not. Marks the model leaves in are removed, with no retry."""
    instruction = check(
        'Click "Save" in the "Login" dialog',
        draft(
            target='"Save"',
            scopes=(DraftElement(text="\u201cLogin\u201d", control='"dialog"'),),
        ),
    ).best
    assert instruction.target == Element("Save")
    assert instruction.scopes[0].text == "Login"


def test_the_value_must_match_exactly_including_case() -> None:
    """Typed text is not folded the way names are."""
    with pytest.raises(InstructionError, match="exactly"):
        check('Type "Ada" into "Name"', draft(action="type", target="Name", value="ada"))


def test_type_and_select_need_a_value() -> None:
    """Typing nothing is an error in the sentence, not an empty string."""
    with pytest.raises(InstructionError, match="needs a value"):
        check("Type into Name", draft(action="type", target="Name"))


def test_click_and_check_take_no_value() -> None:
    """A value on a click means the model misread the sentence."""
    with pytest.raises(InstructionError, match="takes no value"):
        check('Click "Save" Ada', draft(value="Ada"))


def test_every_problem_is_reported_at_once() -> None:
    """The model's correction round sees all of them, not one at a time."""
    with pytest.raises(InstructionError) as caught:
        check('Click "Save"', draft(target="Submit", scopes=("Login",)))
    assert len(caught.value.problems) == 2


# --- several readings, with no model -----------------------------------------------------------


def test_invalid_readings_are_rejected_and_the_rest_kept_in_order() -> None:
    """One bad reading does not sink the others, and the checker says why it was rejected."""
    result = check('Click "Save"', draft(target="Submit"), draft(target="Save"))
    assert [i.target.text for i in result.instructions] == ["Save"]
    assert result.best.target.text == "Save"
    assert len(result.rejected) == 1
    assert result.rejected[0].startswith("reading 1:")


def test_identical_readings_are_collapsed() -> None:
    """Padding with the same reading twice gives one."""
    assert len(check('Click "Save"', draft(), draft()).instructions) == 1


def test_when_every_reading_is_invalid_the_problems_name_each_reading() -> None:
    """The model's correction round sees which reading had which problem."""
    with pytest.raises(InstructionError) as caught:
        check('Click "Save"', draft(target="Zed"), draft(target="Qux"))
    assert [p[:10] for p in caught.value.problems] == ["reading 1:", "reading 2:"]


# --- the parser, with a scripted model ---------------------------------------------------------


def reading(
    target: str,
    *,
    control: str | None = None,
    scopes: tuple[dict, ...] = (),
    action: str = "click",
    value: str | None = None,
) -> dict:
    """One scripted reading. It clicks ``target`` unless told otherwise."""
    answer: dict = {
        "action": action,
        "target": {"text": target, "control": control},
        "scopes": list(scopes),
    }
    if value is not None:
        answer["value"] = value
    return answer


def answer(*readings: dict) -> dict:
    """A scripted model answer holding these readings, best first."""
    return {"readings": list(readings)}


async def test_the_parser_reads_a_sentence() -> None:
    """The model's answer is checked and returned as ranked readings."""
    model, prompts = scripted_model(
        answer(reading("Save", control="button", scopes=({"text": "Register"},)))
    )
    sentence = 'Click "Save" button within "Register"'
    result = await LlmInstructionParser(model).parse(sentence)
    assert len(result.instructions) == 1
    assert result.best.action == "click"
    assert result.best.target == Element("Save", control="button")
    assert result.best.scopes == (Element("Register"),)
    assert sentence in prompts[0]


async def test_a_sentence_without_quotation_marks_is_read_the_same_way() -> None:
    """Quotes are optional: the model finds the names, and the checker checks they are the author's."""
    model, _ = scripted_model(
        answer(
            reading(
                "first name",
                action="type",
                value="Ada",
                scopes=({"text": "individual 2"}, {"text": "applicant details"}),
            )
        )
    )
    sentence = "type Ada into first name within individual 2 within applicant details"
    best = (await LlmInstructionParser(model).parse(sentence)).best
    assert best.target == Element("first name")
    assert best.scopes == (Element("individual 2"), Element("applicant details"))
    assert best.value == "Ada"


async def test_open_wording_gives_several_readings_best_first() -> None:
    """A word that may belong to a region's name or be its control word yields both readings."""
    model, _ = scripted_model(
        answer(
            reading("continue", scopes=({"text": "application form"},)),
            reading("continue", scopes=({"text": "application", "control": "form"},)),
        )
    )
    result = await LlmInstructionParser(model).parse("click continue within application form")
    assert [i.scopes for i in result.instructions] == [
        (Element("application form"),),
        (Element("application", control="form"),),
    ]


async def test_an_invalid_alternative_is_rejected_and_noted() -> None:
    """The good reading is kept, and the rejected one is reported for the step trace."""
    model, _ = scripted_model(answer(reading("Save"), reading("Submit")))
    result = await LlmInstructionParser(model).parse('Click "Save"')
    assert [i.target.text for i in result.instructions] == ["Save"]
    assert result.rejected[0].startswith("reading 2:")


async def test_quotes_the_model_leaves_in_are_stripped_without_a_retry() -> None:
    """A fixable slip costs no second call."""
    model, prompts = scripted_model(answer(reading('"Save"')))
    result = await LlmInstructionParser(model).parse('Click "Save"')
    assert result.best.target == Element("Save")
    assert len(prompts) == 1


async def test_when_no_reading_is_valid_the_model_gets_one_correction() -> None:
    """The model gets the checker's wording and one chance to correct itself."""
    model, prompts = scripted_model(answer(reading("Submit")), answer(reading("Save")))
    result = await LlmInstructionParser(model).parse('Click "Save"')
    assert result.best.target.text == "Save"
    assert len(prompts) == 2


async def test_readings_that_stay_wrong_are_an_instruction_error() -> None:
    """After the one retry the step fails, and nothing is guessed."""
    model, _ = scripted_model(answer(reading("Submit")))
    with pytest.raises(InstructionError, match="Could not read the instruction"):
        await LlmInstructionParser(model, retries=1).parse('Click "Save"')


async def test_more_than_three_readings_is_not_accepted() -> None:
    """The schema caps the number of readings, so padding cannot grow the work."""
    model, _ = scripted_model(answer(*[reading("Save")] * 4))
    with pytest.raises(InstructionError):
        await LlmInstructionParser(model, retries=1).parse('Click "Save"')


async def test_a_verb_that_does_not_exist_is_an_instruction_error() -> None:
    """The schema only allows the supported actions."""
    model, _ = scripted_model({"readings": [{"action": "hover", "target": {"text": "Save"}}]})
    with pytest.raises(InstructionError):
        await LlmInstructionParser(model, retries=1).parse('Hover over "Save"')


async def test_a_blank_instruction_never_calls_the_model() -> None:
    """There is nothing to read, so no tokens are spent."""
    model, prompts = scripted_model(answer(reading("Save")))
    with pytest.raises(InstructionError, match="empty"):
        await LlmInstructionParser(model).parse("   ")
    assert prompts == []
