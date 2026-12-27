"""Takes the values of ``values=`` out of a Playwright trace."""

from __future__ import annotations

import html
import json
import re
from collections.abc import Mapping
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


class TraceCleaner:
    """Copies a trace, putting each secret back as its placeholder.

    A trace holds what was typed, what the page showed and what it sent, so one secret appears in
    several files and spellings. Pictures cannot be cleaned, nor can text that the page has
    encrypted or encoded in another way, such as base64.
    """

    # The files with one JSON object per line, which must stay valid JSON.
    _JSON_LINES = (".trace", ".network")
    # How a picture or a font starts. Changing one would only damage it.
    _PICTURES = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF", b"wOF")
    # How one part of a trace names another, such as "call@12" or a file named after its hash.
    _LINK = re.compile(r"\w+@[0-9a-f-]+|[0-9a-f]{40}(\.\w+)?")
    # What to look for, and the placeholder to write instead.
    _patterns: list[tuple[re.Pattern[str], str]]

    def __init__(self, secrets: Mapping[str, str]) -> None:
        """Hide ``secrets``, given as each value and the name of its placeholder."""
        # The longest first, since one value may be part of another.
        self._patterns = [
            (re.compile("".join(self._spellings(char) for char in value)), f"{{{secrets[value]}}}")
            for value in sorted(secrets, key=len, reverse=True)
        ]

    def clean(self, source: Path, target: Path) -> None:
        """Write a clean copy of the trace ``source`` to ``target``."""
        with ZipFile(source) as before, ZipFile(target, "w", ZIP_DEFLATED) as after:
            for name in before.namelist():
                after.writestr(name, self._clean_file(name, before.read(name)))

    def _clean_file(self, name: str, content: bytes) -> bytes:
        """The content of one file in the trace."""
        if content.startswith(self._PICTURES):
            return content
        if not name.endswith(self._JSON_LINES):
            try:
                return self._hide(content.decode("utf-8")).encode("utf-8")
            except UnicodeDecodeError:
                # An older page. Every byte is a character here, so the rest stays as it was.
                return self._hide(content.decode("latin-1")).encode("latin-1", "replace")
        text = content.decode("utf-8")
        lines = [
            json.dumps(self._clean_json(json.loads(line)), ensure_ascii=False)
            for line in text.split("\n")
            if line
        ]
        return "\n".join(lines).encode("utf-8")

    def _clean_json(self, value: object) -> object:
        """The same structure with its text cleaned. Numbers, such as times, are not secrets."""
        if isinstance(value, str):
            clean = self._hide(value)
            is_whole = any(clean == placeholder for _, placeholder in self._patterns)
            return value if self._LINK.fullmatch(value) and not is_whole else clean
        if isinstance(value, dict):
            return {key: self._clean_json(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._clean_json(item) for item in value]
        return value

    def _hide(self, text: str) -> str:
        """The text with every secret replaced."""
        for pattern, placeholder in self._patterns:
            text = pattern.sub(lambda _, written=placeholder: written, text)
        return text

    @staticmethod
    def _spellings(char: str) -> str:
        """A pattern for one character as it is, or escaped for JSON, a web address or HTML."""
        escaped = json.dumps(char)[1:-1].lstrip("\\") or "\\"
        in_address = "".join(f"%{byte:02x}" for byte in char.encode("utf-8"))
        spellings = [
            r"\\*" + re.escape(char),
            r"\\+(?i:" + re.escape(escaped) + ")",
            f"(?i:{in_address})",
            re.escape(html.escape(char)),
        ]
        if not char.isascii():
            # A page that does not say it is UTF-8 sends another byte, which a trace may not know.
            older = "".join(f"%{byte:02x}" for byte in char.encode("cp1252", "ignore"))
            spellings += [f"(?i:{older})"] if older else []
            spellings.append("\ufffd")
        if char == " ":
            spellings.append(r"\+")
        return "(?:" + "|".join(spellings) + ")"
