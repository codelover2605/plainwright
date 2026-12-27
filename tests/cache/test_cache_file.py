"""One cache file."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from plainwright.engine.cache import CacheEntry, CacheFile, SavedChoice
from plainwright.errors import CacheError


def entry(sentence: str) -> CacheEntry:
    """One saved act sentence."""
    readings = [{"action": "click", "target": {"text": "Save"}}]
    return CacheEntry("act", sentence, readings, "test", 1)


def test_an_entry_comes_back_as_it_was_saved(tmp_path: Path) -> None:
    """Including unusual characters."""
    store = CacheFile(tmp_path / "cache.yaml")
    saved = entry("click Save: yes #1 \u00a3")
    store.add(saved)
    assert store.get("act", saved.sentence) == saved
    assert store.get("condition", saved.sentence) is None


def test_entries_are_kept_in_a_fixed_order(tmp_path: Path) -> None:
    """A diff shows only what changed."""
    first, second = CacheFile(tmp_path / "a.yaml"), CacheFile(tmp_path / "b.yaml")
    for sentence in ("b", "a"):
        first.add(entry(sentence))
    for sentence in ("a", "b"):
        second.add(entry(sentence))
    assert first.path.read_text() == second.path.read_text()


@pytest.mark.parametrize("text", ["- kind: act\n", "{not yaml", "just words", "- 1\n"])
def test_a_damaged_file_is_never_taken_for_empty(tmp_path: Path, text: str) -> None:
    """An empty reading would make locked mode lie and record mode overwrite."""
    path = tmp_path / "cache.yaml"
    path.write_text(text)
    with pytest.raises(CacheError, match="cannot be read"):
        CacheFile(path).add(entry("click Save"))
    assert path.read_text() == text


def test_writers_side_by_side_lose_nothing(tmp_path: Path) -> None:
    """As with tests run in parallel."""
    path = tmp_path / "cache.yaml"
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: CacheFile(path).add(entry(f"click {n}")), range(24)))
    assert all(CacheFile(path).get("act", f"click {n}") for n in range(24))


def test_the_file_is_read_once_until_it_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every step looks here, and a large file takes a good part of a second to read."""
    path = tmp_path / "cache.yaml"
    CacheFile(path).add(entry("click a"))
    reads, load = [], yaml.safe_load

    def counted(text: str) -> object:
        """Load as usual, and count it."""
        reads.append(text)
        return load(text)

    monkeypatch.setattr(yaml, "safe_load", counted)
    for _ in range(5):
        assert CacheFile(path).get("act", "click a")
        assert CacheFile(path).get("act", "click b") is None
    assert len(reads) == 1
    path.write_text(path.read_text().replace("click a", "click bb"))
    assert CacheFile(path).get("act", "click bb")
    assert CacheFile(path).get("act", "click a") is None
    assert len(reads) == 2
    path.unlink()
    assert CacheFile(path).get("act", "click bb") is None


def test_a_second_writer_adds_choices_and_keeps_the_meaning(tmp_path: Path) -> None:
    """Two processes may meet the same new sentence on two pages."""
    file = CacheFile(tmp_path / "cache.yaml")
    file.add(replace(entry("click Save"), choices={"b": SavedChoice("c2", "button")}))
    other = replace(entry("click Save"), readings=[], choices={"a": SavedChoice("c1", "link")})
    file.add(other)
    kept = file.get("act", "click Save")
    assert kept.readings == entry("click Save").readings
    assert list(kept.choices) == ["a", "b"]


def test_choices_are_limited(tmp_path: Path) -> None:
    """A page that differs on every run must not change the file on every run."""
    file = CacheFile(tmp_path / "cache.yaml")
    for number in range(CacheFile.MAX_CHOICES):
        choices = {f"{number:02}": SavedChoice("c1", "button")}
        assert file.add(replace(entry("click Save"), choices=choices))
    before = file.path.read_text()
    extra = replace(entry("click Save"), choices={"new": SavedChoice("c1", "button")})
    assert not file.add(extra)
    assert file.path.read_text() == before
