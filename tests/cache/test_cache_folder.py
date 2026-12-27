"""Which file a sentence is saved in."""

import asyncio
from pathlib import Path

import pytest

from plainwright.engine.cache import CacheEntry, CacheFolder, Caller


def written_in(path: Path, module: str = "tests.test_joint") -> Caller:
    """A line of this file, which is created."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return Caller(str(path), 1, module)


@pytest.mark.parametrize("name", ["flows/applicants.py", "tests/web/test_joint.py", "run.py"])
def test_a_file_of_the_project_keeps_its_place(tmp_path: Path, name: str) -> None:
    """So the two are easy to find from each other, and change together in a pull request."""
    file = CacheFolder("cache").file_for(written_in(tmp_path / name))
    assert file.path == Path("cache", name).with_suffix(".yaml")


def test_code_from_elsewhere_is_saved_by_its_import_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where a package is installed differs from one computer to the next."""
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)
    folder, expected = CacheFolder("cache"), Path("cache/_packages/shared/sign_in.yaml")
    for place in ("project/.venv/Lib/site-packages/shared/sign_in.py", "other/sign_in.py"):
        assert folder.file_for(written_in(tmp_path / place, "shared.sign_in")).path == expected
    typed = folder.file_for(Caller("<stdin>", 1, "__main__"))
    assert typed.path == Path("cache/_packages/__main__.yaml")


def test_a_sentence_is_found_in_any_file(tmp_path: Path) -> None:
    """For when a flow has moved."""
    folder = CacheFolder("cache")
    entry = CacheEntry("act", "click Save", ('click "Save"',))
    assert folder.find("act", "click Save") is None
    folder.file_for(written_in(tmp_path / "a.py")).add(entry)
    assert folder.find("act", "click Save") == entry
    assert folder.find("condition", "click Save") is None


async def test_the_caller_is_the_line_that_wrote_the_sentence() -> None:
    """Even when something else awaits the step."""

    async def step(caller: Caller) -> Caller:
        """Finish later, as a step does."""
        await asyncio.sleep(0)
        return caller

    direct = await step(Caller.find())
    waited = await asyncio.wait_for(step(Caller.find()), 5)
    assert Path(direct.path) == Path(waited.path) == Path(__file__)
    assert waited.line == direct.line + 1
