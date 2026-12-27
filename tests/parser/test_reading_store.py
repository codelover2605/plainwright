"""The file of saved readings."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import yaml

from plainwright.engine.parser.saved_readings import ReadingStore, SavedReading
from plainwright.errors import ReadingError


def entry(sentence: str) -> SavedReading:
    """One saved act sentence."""
    readings = [{"action": "click", "target": {"text": "Save"}}]
    return SavedReading("act", sentence, readings, "test", 1)


def test_an_entry_comes_back_as_it_was_saved(tmp_path: Path) -> None:
    """Including unusual characters."""
    store = ReadingStore(tmp_path / "readings.yaml")
    saved = entry("click Save: yes #1 \u00a3")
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


def test_the_file_is_read_once_until_it_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every step looks here, and a large file takes a good part of a second to read."""
    path = tmp_path / "readings.yaml"
    ReadingStore(path).put(entry("click a"))
    reads, load = [], yaml.safe_load

    def counted(text: str) -> object:
        """Load as usual, and count it."""
        reads.append(text)
        return load(text)

    monkeypatch.setattr(yaml, "safe_load", counted)
    for _ in range(5):
        assert ReadingStore(path).get("act", "click a")
        assert ReadingStore(path).get("act", "click b") is None
    assert len(reads) == 1
    path.write_text(path.read_text().replace("click a", "click bb"))
    assert ReadingStore(path).get("act", "click bb")
    assert ReadingStore(path).get("act", "click a") is None
    assert len(reads) == 2
    path.unlink()
    assert ReadingStore(path).get("act", "click bb") is None
