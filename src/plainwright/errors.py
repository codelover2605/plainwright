"""Exceptions raised by plainwright."""

from __future__ import annotations


class PlainwrightError(Exception):
    """Base class for every error plainwright raises on purpose."""


class BrowserError(PlainwrightError):
    """The page could not be read, for example because it was closed."""

    @staticmethod
    def reason_of(error: Exception) -> str:
        """The first line of a Playwright error, which says what went wrong without the log."""
        return str(error).strip().splitlines()[0]


class SnapshotParseError(PlainwrightError):
    """The snapshot text is not in a shape the parser understands."""

    # The 1-based line number in the snapshot text.
    line_no: int
    # The line that could not be read.
    line: str
    # Why it could not be read.
    reason: str

    def __init__(self, line_no: int, line: str, reason: str) -> None:
        """Build the message from the line number, the line and the reason."""
        super().__init__(f"snapshot line {line_no}: {reason}: {line!r}")
        self.line_no = line_no
        self.line = line
        self.reason = reason


class InstructionError(PlainwrightError):
    """The instruction could not be read into an action, a target and its scopes."""

    # The sentence the author wrote.
    raw: str
    # What was wrong with the reading, one problem per line.
    problems: list[str]

    def __init__(self, raw: str, problems: list[str]) -> None:
        """Build a message that quotes the sentence and lists each problem."""
        lines = [f"Could not read the instruction {raw!r}:"]
        lines.extend(f"  - {problem}" for problem in problems)
        super().__init__("\n".join(lines))
        self.raw = raw
        self.problems = problems


class NotFoundError(PlainwrightError):
    """Nothing on the page matches the instruction."""

    # What was not found, in words that fit the message: "the target 'Save'", "the scope
    # 'Login'", or "'Save' inside 'Login'" when each exists but not together.
    wanted: str
    # The nearest labels on the page, to help fix a typo. May be empty.
    suggestions: list[str]
    # The candidate finder's trace, which says where the search came up empty.
    trace: str

    def __init__(self, wanted: str, suggestions: list[str], trace: str) -> None:
        """Build a message with the nearest labels and the trace."""
        lines = [f"Nothing on the page matches {wanted}."]
        if suggestions:
            lines.append("Nearest labels on the page: " + ", ".join(repr(s) for s in suggestions))
        lines.append("What was checked:")
        lines.append(trace)
        super().__init__("\n".join(lines))
        self.wanted = wanted
        self.suggestions = suggestions
        self.trace = trace


class AmbiguousError(PlainwrightError):
    """More than one element could be meant and none was chosen.

    The author must make the instruction sharper with a scope or other wording, or say which one
    with ``index=``.
    """

    # Why no single element was chosen.
    reason: str
    # One line per candidate, so the author can see what matched.
    options: list[str]

    def __init__(self, reason: str, options: list[str]) -> None:
        """Build a message that lists every candidate."""
        lines = [reason, "Candidates:"]
        lines.extend(f"  - {option}" for option in options)
        super().__init__("\n".join(lines))
        self.reason = reason
        self.options = options


class ActionError(PlainwrightError):
    """The chosen element was found but the action could not be performed on it.

    Raised for a Playwright failure, such as the element never becoming clickable.
    """

    # The verb that failed, such as "click".
    action: str
    # Why it failed.
    reason: str

    def __init__(self, action: str, reason: str) -> None:
        """Build a message from the action and the reason."""
        super().__init__(f"Could not {action}: {reason}")
        self.action = action
        self.reason = reason


class WaitTimeoutError(PlainwrightError):
    """A wait ended before its condition became true."""

    # The sentence the author wrote.
    sentence: str
    # How long was waited, in seconds.
    seconds: float
    # What the last look at the page found.
    actual: str

    def __init__(self, sentence: str, seconds: float, actual: str) -> None:
        """Build a message from the sentence, the time waited and what was last seen."""
        super().__init__(f"Waited {seconds:g}s for {sentence!r}. At the last look: {actual}")
        self.sentence = sentence
        self.seconds = seconds
        self.actual = actual


class AssertionFailedError(PlainwrightError, AssertionError):
    """An assert's condition was not true. It is also an ``AssertionError``, for test runners."""

    # The sentence the author wrote.
    sentence: str
    # What was on the page instead.
    actual: str

    def __init__(self, sentence: str, actual: str) -> None:
        """Build a message from the sentence and what was found."""
        super().__init__(f"Assertion failed: {sentence!r}. Found: {actual}")
        self.sentence = sentence
        self.actual = actual


class ExtractError(PlainwrightError):
    """The chosen element was found but its value could not be read."""

    # Why it failed.
    reason: str

    def __init__(self, reason: str) -> None:
        """Build a message from the reason."""
        super().__init__(f"Could not read the value: {reason}")
        self.reason = reason


class ModelUnavailableError(PlainwrightError):
    """The model could not be reached: no credit, a bad key, a rate limit or a network failure.

    Nothing is wrong with the sentence or the page, so this is raised as it is and never
    retried or turned into another error.
    """


class ModelAnswerError(PlainwrightError):
    """A model call ended without an answer the program can use, even after its retries."""


class ChoiceError(PlainwrightError):
    """The picker's answer could not be used, for example an id that was never offered."""


class CacheError(PlainwrightError):
    """The cache cannot be used: a sentence is not saved, or a file is broken."""


class CacheWarning(UserWarning):
    """The model was asked something about the page that a person should look at."""


class HealedWarning(CacheWarning):
    """A control was renamed. The step used its new name, and a person should check that name."""
