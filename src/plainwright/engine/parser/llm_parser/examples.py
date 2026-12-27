"""The worked examples each prompt shows the model.

They are real drafts, not text, so a test can hold every one to the rules the model's own
answers are held to. Prefer an example to a rule when a sentence is misread.
"""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.parser.llm_parser.draft import (
    DraftAct,
    DraftCondition,
    DraftElement,
    DraftInstruction,
    DraftRead,
)


@dataclass(frozen=True)
class Example:
    """One sentence and how it should be read, best reading first."""

    # The sentence.
    sentence: str
    # Its readings.
    readings: tuple[DraftInstruction, ...]

    def render(self) -> str:
        """The example as the prompt shows it."""
        lines = [
            f"  {number}. {reading.model_dump_json(exclude_none=True, exclude_defaults=True)}"
            for number, reading in enumerate(self.readings, start=1)
        ]
        return "\n".join([self.sentence, *lines])


ACT_EXAMPLES = (
    Example(
        "type Ada into the first name field within guest 2 within booking details",
        (
            DraftInstruction(
                asked_by=["type"],
                action="type",
                target=DraftElement(text="first name", control="field"),
                scopes=[DraftElement(text="guest 2"), DraftElement(text="booking details")],
                value="Ada",
                ignored=["into", "the", "within"],
            ),
        ),
    ),
    Example(
        "navigate to the login button in the login dialog",
        (
            DraftInstruction(
                asked_by=["navigate", "to"],
                action="click",
                target=DraftElement(text="login", control="button"),
                scopes=[DraftElement(text="login", control="dialog")],
                ignored=["the", "in"],
            ),
        ),
    ),
    Example(
        "open Edit in the section for Billing",
        (
            DraftInstruction(
                asked_by=["open"],
                action="click",
                target=DraftElement(text="Edit"),
                scopes=[DraftElement(text="Billing", control="section")],
                ignored=["in", "the", "for"],
            ),
        ),
    ),
    Example(
        'populate "Full name" with "Ada Lovelace" straight away',
        (
            DraftInstruction(
                asked_by=["populate"],
                action="type",
                target=DraftElement(text="Full name"),
                value="Ada Lovelace",
                ignored=["with", "straight", "away"],
            ),
        ),
    ),
    Example(
        "go for Mrs in the title dropdown",
        (
            DraftInstruction(
                asked_by=["go", "for"],
                action="select",
                target=DraftElement(text="title", control="dropdown"),
                value="Mrs",
                ignored=["in", "the"],
            ),
        ),
    ),
    Example(
        "agree to the terms of use",
        (
            DraftInstruction(
                asked_by=["agree", "to"],
                action="check",
                target=DraftElement(text="terms of use"),
                ignored=["the"],
            ),
        ),
    ),
    Example(
        "opt out of marketing emails",
        (
            DraftInstruction(
                asked_by=["opt", "out", "of"],
                action="uncheck",
                target=DraftElement(text="marketing emails"),
                ignored=[],
            ),
        ),
    ),
    Example(
        "click the item containing Order #",
        (
            DraftInstruction(
                asked_by=["click"],
                action="click",
                target=DraftElement(text="Order #", control="item", partial=True),
                ignored=["the", "containing"],
            ),
        ),
    ),
    Example(
        "click continue within application form",
        (
            DraftInstruction(
                asked_by=["click"],
                action="click",
                target=DraftElement(text="continue"),
                scopes=[DraftElement(text="application", control="form")],
                ignored=["within"],
            ),
            DraftInstruction(
                asked_by=["click"],
                action="click",
                target=DraftElement(text="continue"),
                scopes=[DraftElement(text="application form")],
                ignored=["within"],
            ),
        ),
    ),
    Example(
        "close the menu by pressing Done",
        (
            DraftInstruction(
                asked_by=["pressing"],
                action="click",
                target=DraftElement(text="Done"),
                ignored=["close", "the", "menu", "by"],
            ),
        ),
    ),
    Example(
        "close the Filters panel",
        (
            DraftInstruction(
                asked_by=["close"],
                action="unsupported",
                target=None,
                ignored=["the", "Filters", "panel"],
                reason="say what to press to close it, such as: click Close within Filters.",
            ),
        ),
    ),
    Example(
        "delete Account",
        (
            DraftInstruction(
                asked_by=["delete"],
                action="click",
                target=DraftElement(text="delete Account"),
                ignored=[],
            ),
        ),
    ),
    Example(
        "drag the Invoices card from Inbox onto the Archive column",
        (
            DraftAct(
                asked_by=["drag", "onto"],
                action="drag",
                target=DraftElement(text="Invoices", control="card"),
                scopes=[DraftElement(text="Inbox")],
                destination=DraftElement(text="Archive", control="column"),
                ignored=["the", "from"],
            ),
        ),
    ),
    Example(
        "hit the down arrow in the City box",
        (
            DraftInstruction(
                asked_by=["hit"],
                action="press",
                target=DraftElement(text="City", control="box"),
                value="down arrow",
                ignored=["the", "in"],
            ),
        ),
    ),
    Example(
        "scroll down to the Contact section",
        (
            DraftInstruction(
                asked_by=["scroll", "to"],
                action="scroll_to",
                target=DraftElement(text="Contact", control="section"),
                ignored=["down", "the"],
            ),
        ),
    ),
    Example(
        "scroll all the way down to the bottom",
        (
            DraftInstruction(
                asked_by=["scroll"],
                action="scroll",
                target=None,
                value="bottom",
                ignored=["all", "the", "way", "down", "to"],
            ),
        ),
    ),
    Example(
        "do not click Save",
        (
            DraftInstruction(
                asked_by=["do", "not", "click"],
                action="unsupported",
                target=None,
                ignored=["Save"],
                reason="it asks for nothing to be done. Leave the step out.",
            ),
        ),
    ),
    Example(
        "click the 2nd Delete button",
        (
            DraftInstruction(
                asked_by=["click", "2nd"],
                action="unsupported",
                target=None,
                ignored=["the", "Delete", "button"],
                reason="a sentence cannot pick by position. Leave out 2nd and pass index=2.",
            ),
        ),
    ),
)

CONDITION_EXAMPLES = (
    Example(
        "the Save button should no longer be locked",
        (
            DraftCondition(
                asked_by=["no", "longer", "be", "locked"],
                action="enabled",
                target=DraftElement(text="Save", control="button"),
                ignored=["the", "should"],
            ),
        ),
    ),
    Example(
        "nobody can press Continue yet",
        (
            DraftCondition(
                asked_by=["nobody", "can", "press"],
                action="disabled",
                target=DraftElement(text="Continue"),
                ignored=["yet"],
            ),
        ),
    ),
    Example(
        '"Username is required" pops up',
        (
            DraftCondition(
                asked_by=["pops", "up"],
                action="visible",
                target=DraftElement(text="Username is required"),
                ignored=[],
            ),
        ),
    ),
    Example(
        "the page says 'Thanks for your order'",
        (
            DraftCondition(
                asked_by=["says"],
                action="visible",
                target=DraftElement(text="Thanks for your order"),
                ignored=["the", "page"],
            ),
        ),
    ),
    Example(
        "the loading message is done",
        (
            DraftCondition(
                asked_by=["is", "done"],
                action="hidden",
                target=DraftElement(text="loading", control="message"),
                ignored=["the"],
            ),
        ),
    ),
    Example(
        "there is no warning message",
        (
            DraftCondition(
                asked_by=["there", "is", "no"],
                action="hidden",
                target=DraftElement(text="warning", control="message"),
                ignored=[],
            ),
        ),
    ),
    Example(
        "First Name within Guest 2 is Ada",
        (
            DraftCondition(
                asked_by=["is"],
                action="has_value",
                target=DraftElement(text="First Name"),
                scopes=[DraftElement(text="Guest 2")],
                value="Ada",
                ignored=["within"],
            ),
        ),
    ),
    Example(
        "City within the Delivery form reads Leeds",
        (
            DraftCondition(
                asked_by=["reads"],
                action="has_value",
                target=DraftElement(text="City"),
                scopes=[DraftElement(text="Delivery", control="form")],
                value="Leeds",
                ignored=["within", "the"],
            ),
        ),
    ),
    Example(
        "Status is not Error",
        (
            DraftCondition(
                asked_by=["is", "not"],
                action="not_has_value",
                target=DraftElement(text="Status"),
                value="Error",
                ignored=[],
            ),
        ),
    ),
    Example(
        "the Notes field mentions urgent somewhere",
        (
            DraftCondition(
                asked_by=["mentions", "somewhere"],
                action="contains",
                target=DraftElement(text="Notes", control="field"),
                value="urgent",
                ignored=["the"],
            ),
        ),
    ),
    Example(
        "Total is at least 40",
        (
            DraftCondition(
                asked_by=["is", "at", "least"],
                action="unsupported",
                target=None,
                ignored=["Total", "40"],
                reason="only equal, not equal and contains can be checked. Extract the value "
                "and compare it in code.",
            ),
        ),
    ),
)

EXTRACT_EXAMPLES = (
    Example(
        "get me the First Name within the Guest 1 form",
        (
            DraftRead(
                asked_by=["get"],
                action="read",
                target=DraftElement(text="First Name"),
                scopes=[DraftElement(text="Guest 1", control="form")],
                ignored=["me", "the", "within"],
            ),
        ),
    ),
    Example(
        "what is the Sort by dropdown set to",
        (
            DraftRead(
                asked_by=["what", "is", "set", "to"],
                action="read",
                target=DraftElement(text="Sort by", control="dropdown"),
                ignored=["the"],
            ),
        ),
    ),
    Example(
        "count the rows in Orders",
        (
            DraftRead(
                asked_by=["count"],
                action="unsupported",
                target=None,
                ignored=["the", "rows", "in", "Orders"],
                reason="only the text of one element can be read, and things cannot be counted.",
            ),
        ),
    ),
)
