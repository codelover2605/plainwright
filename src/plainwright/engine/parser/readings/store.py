"""The committed file of saved readings."""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from plainwright.errors import ReadingError


@dataclass(frozen=True)
class SavedReading:
    """How one sentence was read."""

    # "act", "condition" or "extract".
    kind: str
    # The sentence, as the author wrote it.
    sentence: str
    # The model's readings that passed the hard rules, best first, as plain data.
    readings: list[dict[str, Any]]
    # Why a person must look before it may run. Empty when it may, or once they have.
    needs_review: list[str]
    # Which model and prompt version read it.
    model: str
    prompt: int


class ReadingStore:
    """Reads and writes the file of saved readings.

    Entries are kept in a fixed order, so a diff shows only what changed. A write merges with
    what is on disk and replaces the file in one move, behind a lock file, so that test
    processes running side by side do not damage it or lose each other's entries.
    """

    # The note at the top of the file, for whoever opens it.
    _HEADER = (
        "# How each sentence was read. Review changes like code.\n"
        "# Approve an entry by deleting its needs_review lines. Delete an entry to read it again.\n"
    )
    # How long to wait for another process to finish writing, in seconds.
    _LOCK_SECONDS = 10.0

    # The file.
    _path: Path

    def __init__(self, path: Path | str) -> None:
        """Keep readings in ``path``."""
        self._path = Path(path)

    @property
    def path(self) -> Path:
        """The file."""
        return self._path

    def get(self, kind: str, sentence: str) -> SavedReading | None:
        """The saved reading of this sentence, or None."""
        return self._load().get((kind, sentence))

    def put(self, entry: SavedReading) -> None:
        """Save the reading, replacing any earlier one of the same sentence."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._locked():
            entries = self._load()
            entries[(entry.kind, entry.sentence)] = entry
            self._write([entries[key] for key in sorted(entries)])

    def _load(self) -> dict[tuple[str, str], SavedReading]:
        """Every entry in the file. A file that cannot be understood is an error, not empty."""
        if not self._path.is_file():
            return {}
        try:
            items = yaml.safe_load(self._path.read_text(encoding="utf-8")) or []
            entries = [
                SavedReading(
                    kind=item["kind"],
                    sentence=item["sentence"],
                    readings=list(item["readings"]),
                    needs_review=list(item.get("needs_review") or []),
                    model=item["recorded"]["model"],
                    prompt=item["recorded"]["prompt"],
                )
                for item in items
            ]
        except (yaml.YAMLError, KeyError, TypeError, AttributeError) as error:
            raise ReadingError(f"{self._path} cannot be read: {error!r}") from error
        return {(entry.kind, entry.sentence): entry for entry in entries}

    def _write(self, entries: list[SavedReading]) -> None:
        """Replace the file with these entries."""
        items = []
        for entry in entries:
            item: dict[str, Any] = {
                "kind": entry.kind,
                "sentence": entry.sentence,
                "readings": entry.readings,
            }
            if entry.needs_review:
                item["needs_review"] = entry.needs_review
            item["recorded"] = {"model": entry.model, "prompt": entry.prompt}
            items.append(item)
        body = yaml.safe_dump(items, sort_keys=False, allow_unicode=True, width=100)
        temporary = self._path.with_name(f"{self._path.name}.{os.getpid()}.tmp")
        temporary.write_text(self._HEADER + body, encoding="utf-8")
        os.replace(temporary, self._path)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Hold the lock file while the body runs."""
        lock = self._path.with_name(f"{self._path.name}.lock")
        deadline = time.monotonic() + self._LOCK_SECONDS
        while True:
            try:
                os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except (FileExistsError, PermissionError) as error:
                if time.monotonic() > deadline:
                    raise ReadingError(
                        f"{lock} has been there too long. Delete it if no tests are running."
                    ) from error
                time.sleep(0.05)
        try:
            yield
        finally:
            lock.unlink(missing_ok=True)
