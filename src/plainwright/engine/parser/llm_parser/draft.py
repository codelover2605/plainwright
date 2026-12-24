"""What the model must answer with when it reads an instruction."""

from __future__ import annotations

from pydantic import BaseModel, Field

from plainwright.engine.parser.verbs import ActVerb, CheckVerb, ReadVerb


class DraftElement(BaseModel):
    """One thing the author named: the element to act on, or a region around it."""

    # The name, copied from the sentence.
    text: str = Field(
        description="The name, copied exactly from the sentence, without quotation marks and "
        "without a word that only says what kind of thing it is."
    )
    # The author's word for the kind of thing it is, if they wrote one.
    control: str | None = Field(
        default=None,
        description="The word the author used for the kind of thing it is, such as button, "
        "dropdown or dialog, copied exactly. null if they wrote none.",
    )
    # True when the author says the name is only a fragment of the real one.
    partial: bool = Field(
        default=False,
        description="True only if the author says the name is partial or a fragment, for "
        "example 'containing' or 'starts with'. Otherwise false.",
    )


class DraftInstruction(BaseModel):
    """The model's reading of one sentence. It is a draft: code checks it before it is used."""

    # The verb, one of the supported actions.
    action: ActVerb = Field(description="The action the author wants performed.")
    # The element to act on.
    target: DraftElement = Field(description="The element to act on.")
    # The regions the target sits in, in the order written.
    scopes: list[DraftElement] = Field(
        default_factory=list,
        description="The regions the element sits in, in the order written. Empty if the "
        "sentence names no region.",
    )
    # The text to type or the option to select.
    value: str | None = Field(
        default=None,
        description="For type and select, the text or option, copied exactly including case. "
        "null for every other action.",
    )


class DraftParseResult(BaseModel):
    """What the model answers with: one to three readings of the sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftInstruction] = Field(
        min_length=1,
        max_length=3,
        description="One to three readings of the instruction, most likely first. Give more "
        "than one only when the wording is genuinely open, for example where a name ends or "
        "whether a word belongs to the name. Each reading must differ in its target, its scopes "
        "or its control words. Do not pad with trivial variants.",
    )


class DraftCondition(DraftInstruction):
    """The model's reading of a wait or assert sentence."""

    # The condition, one of the supported ones.
    action: CheckVerb = Field(description="The condition the sentence is about.")
    # The expected value, for has_value and contains.
    value: str | None = Field(
        default=None,
        description="For has_value, not_has_value, contains and not_contains, the text given, "
        "copied exactly including case. null for every other condition.",
    )


class DraftRead(DraftInstruction):
    """The model's reading of an extract sentence."""

    # Always "read": extracting only ever reads.
    action: ReadVerb = Field(default="read", description="Always read.")


class DraftConditionResult(DraftParseResult):
    """One to three readings of a wait or assert sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftCondition] = Field(min_length=1, max_length=3)


class DraftReadResult(DraftParseResult):
    """One to three readings of an extract sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftRead] = Field(min_length=1, max_length=3)
