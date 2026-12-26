"""What the model must answer with when it reads an instruction."""

from __future__ import annotations

from pydantic import BaseModel, Field

from plainwright.engine.parser.verbs import ActVerb, CheckVerb, ReadVerb, Unsupported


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
        description="True only if the author says the name is a fragment of a longer one.",
    )


class DraftInstruction(BaseModel):
    """The model's reading of one sentence. It is a draft: code checks it before it is used.

    The words that asked for the verb come first, so the model finds its evidence before it
    chooses.
    """

    # The author's words that ask for the verb.
    asked_by: list[str] = Field(
        description="The words of the sentence that say what is asked, copied exactly."
    )
    # The verb, or "unsupported".
    action: ActVerb | Unsupported = Field(
        description="What is asked, by its meaning. unsupported if no action does all of it."
    )
    # The element the verb is about. None when unsupported, and for an action on the whole page.
    target: DraftElement | None = Field(
        description="The element the sentence is about. null when unsupported, or when the "
        "action is on the whole page."
    )
    # The regions the target sits in, in the order written.
    scopes: list[DraftElement] = Field(
        default_factory=list,
        description="The regions the element sits in, in the order written. Empty if none.",
    )
    # The text to type, the option to select or the value expected.
    value: str | None = Field(
        default=None,
        description="The value given for an action that takes one, copied exactly including "
        "case. Otherwise null.",
    )
    # The words that changed nothing.
    ignored: list[str] = Field(
        description="Every other word of the sentence, small words included."
    )
    # Why no verb fits, for the author.
    reason: str | None = Field(
        default=None,
        description="Only when unsupported: what cannot be done, and how to reword the "
        "sentence if that would help.",
    )


class DraftAct(DraftInstruction):
    """The model's reading of an act sentence."""

    # Where a drag ends.
    destination: DraftElement | None = Field(
        default=None, description="Only for drag: the element it is dropped on. Otherwise null."
    )


class DraftCondition(DraftInstruction):
    """The model's reading of a wait or assert sentence."""

    # The condition, or "unsupported".
    action: CheckVerb | Unsupported = Field(
        description="What must be true, by its meaning. unsupported if no condition says all of it."
    )


class DraftRead(DraftInstruction):
    """The model's reading of an extract sentence."""

    # "read", or "unsupported".
    action: ReadVerb | Unsupported = Field(
        description="read, or unsupported if more than one element's text is asked for."
    )


class DraftParseResult(BaseModel):
    """What the model answers with: one to three readings of the sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftInstruction] = Field(
        min_length=1,
        max_length=3,
        description="One to three readings, most likely first. More than one only when it is "
        "genuinely open where a name ends or what a word belongs to.",
    )


class DraftActResult(DraftParseResult):
    """One to three readings of an act sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftAct] = Field(min_length=1, max_length=3)


class DraftConditionResult(DraftParseResult):
    """One to three readings of a wait or assert sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftCondition] = Field(min_length=1, max_length=3)


class DraftReadResult(DraftParseResult):
    """One to three readings of an extract sentence, best first."""

    # The readings, most likely first.
    readings: list[DraftRead] = Field(min_length=1, max_length=3)
