"""The folder that holds every cache file."""

from __future__ import annotations

from pathlib import Path

from plainwright.engine.cache.cache_entry import CacheEntry
from plainwright.engine.cache.cache_file import CacheFile
from plainwright.engine.cache.caller import Caller


class CacheFolder:
    """Gives each file of tests or flows a cache file of its own, in the same place.

    ``flows/applicants.py`` has ``plainwright-cache/flows/applicants.yaml``. A sentence is saved
    with the file it is written in, so a flow is saved once, however many tests call it.
    """

    # Where code from an installed package, or from outside the project, is kept.
    _PACKAGES = "_packages"
    # The folders that packages are installed in. They may be inside the project.
    _INSTALLED = frozenset({"site-packages", "dist-packages"})

    # The folder.
    _path: Path
    # The project: the folder that the tests run in.
    _project: Path

    def __init__(self, path: Path | str) -> None:
        """Keep cache files in ``path``, for the project in the working directory."""
        self._path = Path(path)
        self._project = Path.cwd().resolve()

    def file_for(self, caller: Caller) -> CacheFile:
        """The cache file for sentences written in the caller's file."""
        source = Path(caller.path).resolve()
        is_ours = source.is_file() and source.is_relative_to(self._project)
        if is_ours and not self._INSTALLED.intersection(source.parts):
            place = source.relative_to(self._project)
        else:
            # Its path differs from one computer to the next. Its import name does not.
            place = Path(self._PACKAGES, *caller.module.split("."))
        return CacheFile(self._path / place.parent / f"{place.stem}.yaml")

    def find(self, kind: str, sentence: str) -> CacheEntry | None:
        """An entry for the sentence in any file, so that a moved sentence is not read again."""
        for path in sorted(self._path.rglob("*.yaml")):
            entry = CacheFile(path).get(kind, sentence)
            if entry is not None:
                return entry
        return None
