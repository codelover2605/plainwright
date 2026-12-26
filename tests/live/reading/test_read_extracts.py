"""Does the model understand which value an extract sentence asks for?"""

import pytest
from sentences import read

from plainwright.engine.parser import EXTRACT_PARSING


@pytest.mark.parametrize(
    ("sentence", "target"),
    [
        ("what is the value of Order number", "order number"),
        ("get me the text of the Status field", "status"),
    ],
)
async def test_an_extract_is_understood(sentence: str, target: str) -> None:
    """The name is found without the words around it."""
    best = await read(EXTRACT_PARSING, sentence)
    assert (best.action, best.target.text.casefold(), best.value) == ("read", target, None)
