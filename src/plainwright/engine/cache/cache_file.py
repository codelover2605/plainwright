"""One committed cache file."""

from __future__ import annotations

import os
import time
from dataclasses import replace
from pathlib import Path
from typing import ClassVar

import yaml

from plainwright.engine.cache.cache_entry import CacheEntry
from plainwright.engine.cache.entry_layout import EntryLayout
from plainwright.errors import CacheError


class CacheFile:
    """Reads and writes the entries for the sentences of one source file.

    Entries are kept in a fixed order, so a diff shows only what changed. A write merges with
    what is on disk and replaces the file in one move, behind a lock file, so that test
    processes running side by side do not damage it or lose each other's entries.

    The file is read once and kept in memory for the whole process. It is read again only
    when it has changed on disk.
    """

    # The note at the top of the file, for whoever opens it.
    _HEADER = (
        "# How each sentence was understood. Review changes like code.\n"
        "# Delete an entry to have the model asked again.\n"
    )
    # The most choices kept for a sentence. One whose matches change on every run would otherwise
    # change the file on every run.
    MAX_CHOICES = 20
    # The most names kept for a target. A page that renames it on every run is no use to save.
    MAX_NAMES = 3
    # How long to wait for another process to finish, in seconds.
    _LOCK_SECONDS = 10.0

    # What each file held when it was last read, and the stamp it had then.
    _loaded: ClassVar[dict[Path, tuple[tuple[int, ...], dict[tuple[str, str], CacheEntry]]]] = {}
    # The file.
    _path: Path
    # How an entry is written in it.
    _layout: EntryLayout

    def __init__(self, path: Path | str) -> None:
        """Keep entries in ``path``."""
        self._path = Path(path)
        self._layout = EntryLayout()

    @property
    def path(self) -> Path:
        """The file."""
        return self._path

    def get(self, kind: str, sentence: str) -> CacheEntry | None:
        """The entry for this sentence, or None."""
        return self._load().get((kind, sentence))

    def add(self, entry: CacheEntry) -> bool:
        """Save the entry. False when something was left out because there is too much of it.

        When the sentence is already there, its meaning stays, and only new choices and names
        are added.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        lock = self._take_lock()
        try:
            # From the disk, so that nothing another process has just written is lost.
            entries = self._read()
            key = (entry.kind, entry.sentence)
            known = entries.get(key, replace(entry, choices={}, found_as=()))
            names = tuple(dict.fromkeys((*known.found_as, *entry.found_as)))
            found_as = names[: self.MAX_NAMES]
            choices = dict(known.choices)
            for fingerprint, choice in entry.choices.items():
                if len(choices) < self.MAX_CHOICES:
                    choices[fingerprint] = choice
            merged = replace(known, choices=choices, found_as=found_as)
            if entries.get(key) != merged:
                entries[key] = merged
                self._write([entries[key] for key in sorted(entries)])
            return entry.choices.keys() <= choices.keys() and names == found_as
        finally:
            lock.unlink(missing_ok=True)

    def _load(self) -> dict[tuple[str, str], CacheEntry]:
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

    def _read(self) -> dict[tuple[str, str], CacheEntry]:
        """Every entry in the file. A file that cannot be understood is an error, not empty."""
        if not self._path.is_file():
            return {}
        try:
            items = yaml.safe_load(self._path.read_text(encoding="utf-8")) or []
            entries = [self._layout.entry(item) for item in items]
        except (yaml.YAMLError, KeyError, TypeError, ValueError, AttributeError) as error:
            raise CacheError(
                f"{self._path} cannot be read: {error!r}. If an earlier version of plainwright "
                "wrote it, delete it and run the tests again to save them anew."
            ) from error
        return {(entry.kind, entry.sentence): entry for entry in entries}

    def _write(self, entries: list[CacheEntry]) -> None:
        """Replace the file with these entries."""
        body = "\n".join(self._layout.text(entry) for entry in entries)
        temporary = self._path.with_name(f"{self._path.name}.{os.getpid()}.tmp")
        temporary.write_text(self._HEADER + "\n" + body, encoding="utf-8")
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
                    raise CacheError(
                        f"{lock} has been there too long. Delete it if no tests are running."
                    ) from error
                time.sleep(0.05)
