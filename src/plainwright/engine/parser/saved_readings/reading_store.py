"""The committed file of saved readings."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

import yaml

from plainwright.errors import ReadingError


@dataclass(frozen=True)
class SavedReading:
    """How one sentence was read."""

    # "act", "condition" or "extract".
    kind: str
    # The sentence, as the author wrote it.
    sentence: str
    # The model's readings that passed the checks, best first, as plain data.
    readings: list[dict[str, Any]]
    # Which model read it.
    model: str
    # The version of the prompt it was read with.
    prompt: int


class ReadingStore:
    """Reads and writes the file of saved readings.

    Entries are kept in a fixed order, so a diff shows only what changed. A write merges with
    what is on disk and replaces the file in one move, behind a lock file, so that test
    processes running side by side do not damage it or lose each other's entries.

    The file is read once and kept in memory for every store in the process. It is read again only
    when it has changed on disk.
    """

    # The note at the top of the file, for whoever opens it.
    _HEADER = (
        "# How each sentence was read. Review changes like code.\n"
        "# Delete an entry to have it read again.\n"
    )
    # How long to wait for another process to finish writing, in seconds.
    _LOCK_SECONDS = 10.0

    # What each file held when it was last read, and the stamp it had then.
    _loaded: ClassVar[dict[Path, tuple[tuple[int, ...], dict[tuple[str, str], SavedReading]]]] = {}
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
        lock = self._take_lock()
        try:
            # From the disk, so that nothing another process has just written is lost.
            entries = self._read()
            entries[(entry.kind, entry.sentence)] = entry
            self._write([entries[key] for key in sorted(entries)])
        finally:
            lock.unlink(missing_ok=True)

    def _load(self) -> dict[tuple[str, str], SavedReading]:
        """Every entry, from memory when the file has not changed. Never change the result."""
        if not self._path.is_file():
            return {}
        # Before reading: a change made meanwhile then shows as a new stamp next time.
        status = self._path.stat()
        stamp = (status.st_mtime_ns, status.st_size, status.st_ino)
        path = self._path.absolute()
        loaded = self._loaded.get(path)
        if loaded is None or loaded[0] != stamp:
            loaded = (stamp, self._read())
            self._loaded[path] = loaded
        return loaded[1]

    def _read(self) -> dict[tuple[str, str], SavedReading]:
        """Every entry in the file. A file that cannot be understood is an error, not empty.

        An entry an earlier version marked ``needs_review`` was never approved, so it counts as
        not recorded.
        """
        if not self._path.is_file():
            return {}
        try:
            items = yaml.safe_load(self._path.read_text(encoding="utf-8")) or []
            entries = [
                SavedReading(
                    kind=item["kind"],
                    sentence=item["sentence"],
                    readings=list(item["readings"]),
                    model=item["recorded"]["model"],
                    prompt=item["recorded"]["prompt"],
                )
                for item in items
                if not item.get("needs_review")
            ]
        except (yaml.YAMLError, KeyError, TypeError, AttributeError) as error:
            raise ReadingError(f"{self._path} cannot be read: {error!r}") from error
        return {(entry.kind, entry.sentence): entry for entry in entries}

    def _write(self, entries: list[SavedReading]) -> None:
        """Replace the file with these entries."""
        items = []
        for entry in entries:
            items.append(
                {
                    "kind": entry.kind,
                    "sentence": entry.sentence,
                    "readings": entry.readings,
                    "recorded": {"model": entry.model, "prompt": entry.prompt},
                }
            )
        body = yaml.safe_dump(items, sort_keys=False, allow_unicode=True, width=100)
        temporary = self._path.with_name(f"{self._path.name}.{os.getpid()}.tmp")
        temporary.write_text(self._HEADER + body, encoding="utf-8")
        os.replace(temporary, self._path)

    def _take_lock(self) -> Path:
        """Create the lock file, waiting while another process has it. Delete it when done."""
        lock = self._path.with_name(f"{self._path.name}.lock")
        deadline = time.monotonic() + self._LOCK_SECONDS
        while True:
            try:
                os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return lock
            except (FileExistsError, PermissionError) as error:
                if time.monotonic() > deadline:
                    raise ReadingError(
                        f"{lock} has been there too long. Delete it if no tests are running."
                    ) from error
                time.sleep(0.05)
