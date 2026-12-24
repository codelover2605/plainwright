"""The file of saved readings."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from plainwright.engine.parser.readings import ReadingStore, SavedReading
from plainwright.errors import ReadingError


def entry(sentence: str, *needs_review: str) -> SavedReading:
    """One saved act sentence."""
    readings = [{"action": "click", "target": {"text": "Save"}}]
    return SavedReading("act", sentence, readings, list(needs_review), "test", 1)


def test_an_entry_comes_back_as_it_was_saved(tmp_path: Path) -> None:
    """Including what needs review, and unusual characters."""
    store = ReadingStore(tmp_path / "readings.yaml")
    saved = entry("click Save: yes #1 \u00a3", "leaves out 'yes'")
    store.put(saved)
    assert store.get("act", saved.sentence) == saved
    assert store.get("condition", saved.sentence) is None


def test_entries_are_kept_in_a_fixed_order(tmp_path: Path) -> None:
    """A diff shows only what changed."""
    first, second = ReadingStore(tmp_path / "a.yaml"), ReadingStore(tmp_path / "b.yaml")
    for sentence in ("b", "a"):
        first.put(entry(sentence))
    for sentence in ("a", "b"):
        second.put(entry(sentence))
    assert first.path.read_text() == second.path.read_text()


@pytest.mark.parametrize("text", ["- kind: act\n", "{not yaml", "just words", "- 1\n"])
def test_a_damaged_file_is_never_taken_for_empty(tmp_path: Path, text: str) -> None:
    """An empty reading would make locked mode lie and record mode overwrite."""
    path = tmp_path / "readings.yaml"
    path.write_text(text)
    with pytest.raises(ReadingError, match="cannot be read"):
        ReadingStore(path).put(entry("click Save"))
    assert path.read_text() == text


def test_writers_side_by_side_lose_nothing(tmp_path: Path) -> None:
    """As with tests run in parallel."""
    path = tmp_path / "readings.yaml"
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: ReadingStore(path).put(entry(f"click {n}")), range(24)))
    assert all(ReadingStore(path).get("act", f"click {n}") for n in range(24))
