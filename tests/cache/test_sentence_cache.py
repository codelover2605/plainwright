"""What a step saves, when, and what it does with it next time."""

import warnings
from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright import Plainwright
from plainwright.engine.cache import (
    CacheFolder,
    CacheMode,
    CacheSettings,
    Caller,
    SentenceCache,
)
from plainwright.engine.executors.shared import Executor
from plainwright.errors import (
    AmbiguousError,
    AssertionFailedError,
    CacheError,
    CacheWarning,
    InstructionError,
    NotFoundError,
)
from plainwright.llm import LlmSettings

SAVE = "<button onclick=\"window.clicked='save'\">Save</button>"
# Two buttons that only their sections tell apart.
TWO = """
<section aria-label="Address"><button onclick="window.clicked='address'">Save</button></section>
<section aria-label="Rewards"><button onclick="window.clicked='rewards'">Save</button></section>
"""
SECOND = {"group": "g1", "candidate_id": "c2", "reason": ""}


@pytest.fixture
def test_file(tmp_path: Path) -> Caller:
    """A test in the project, with its cache in cache/test_it.yaml."""
    (tmp_path / "test_it.py").touch()
    return Caller(str(tmp_path / "test_it.py"), 7, "test_it")


CACHE = Path("cache/test_it.yaml")


def with_cache(executor: Executor, kind: str, mode: CacheMode) -> Executor:
    """The executor, using the cache folder."""
    executor.cache = SentenceCache(executor._parser, CacheFolder("cache"), kind, mode)
    return executor


async def test_a_sentence_is_read_once(browser_page: Page, test_file: Caller) -> None:
    """Later runs, in any mode, use what was saved."""
    await browser_page.set_content(SAVE)
    act = with_cache(Scripted(browser_page, reading("click", "Save")).act(), "act", "record")
    first = await act.run("click Save", caller=test_file)
    for mode in ("record", "locked", "strict"):
        # A model that would give another answer.
        act = Scripted(browser_page, reading("click", "Other")).act()
        again = await with_cache(act, "act", mode).run("click Save", caller=test_file)
        assert again.instruction == first.instruction


async def test_a_step_that_fails_saves_nothing(browser_page: Page, test_file: Caller) -> None:
    """The model may have misread the sentence. The error says how it was read."""
    act = Scripted(browser_page, reading("click", "Save", "Login")).act(seconds=0.1)
    with pytest.raises(NotFoundError) as caught:
        await with_cache(act, "act", "record").run("click Save within Login", caller=test_file)
    assert caught.value.__notes__ == ['Understood as: click "Save" within "Login"']
    assert not CACHE.exists()


async def test_a_saved_check_still_fails_and_stays_saved(
    browser_page: Page, test_file: Caller
) -> None:
    """The question is saved, never the answer. Asking again might hide a fault in the page."""
    status = reading("has_value", "Status", value="Paid")
    page = "<label>Status <input value='{}'></label>"
    await browser_page.set_content(page.format("Paid"))
    check = with_cache(Scripted(browser_page, status).expect(), "condition", "record")
    assert await check.run("Status is Paid", caller=test_file)
    saved = CACHE.read_text()
    await browser_page.set_content(page.format("Pending"))
    with pytest.raises(AssertionFailedError, match="Pending") as caught:
        await check.run("Status is Paid", caller=test_file)
    assert caught.value.__notes__ == [
        'Understood as: has value "Paid" in "Status"',
        "That is saved in cache/test_it.yaml. Delete the entry if it is wrong.",
    ]
    assert CACHE.read_text() == saved


@pytest.mark.parametrize("mode", ["locked", "strict"])
async def test_a_new_sentence_is_refused_in_ci(
    browser_page: Page, test_file: Caller, mode: CacheMode
) -> None:
    """Nobody has seen what it was taken to mean."""
    await browser_page.set_content(SAVE)
    act = with_cache(Scripted(browser_page, reading("click", "Save")).act(), "act", mode)
    with pytest.raises(CacheError, match="not saved in cache/test_it.yaml"):
        await act.run("click Save", caller=test_file)
    assert await clicked(browser_page) is None


async def test_a_hand_edit_is_checked(browser_page: Page, test_file: Caller) -> None:
    """A reviewer cannot type in a name that the sentence does not have."""
    await browser_page.set_content(SAVE)
    act = with_cache(Scripted(browser_page, reading("click", "Save")).act(), "act", "record")
    await act.run("click Save", caller=test_file)
    saved = CACHE.read_text()
    CACHE.write_text(saved.replace('means: click "Save"', 'means: click "Delete"'))
    with pytest.raises(InstructionError):
        await act.run("click Save", caller=test_file)
    for unusable in ("click Save", 'visible "Save"', 'press "Save" in'):
        CACHE.write_text(saved.replace('means: click "Save"', f"means: {unusable}"))
        with pytest.raises(CacheError, match="not valid"):
            await act.run("click Save", caller=test_file)


async def test_a_name_is_not_cut_short_by_the_cache(browser_page: Page, test_file: Caller) -> None:
    """The words that a reading leaves out are not saved, and still count against it."""
    await browser_page.set_content("<button>draft</button><button>Delete draft</button>")
    step = reading("click", "draft") | {"asked_by": ["delete"], "ignored": []}
    act = with_cache(Scripted(browser_page, step).act(seconds=0.2), "act", "strict")
    CACHE.parent.mkdir()
    CACHE.write_text('- act: delete draft\n  means: click "draft"\n')
    with pytest.raises(AmbiguousError, match="longer label"):
        await act.run("delete draft", caller=test_file)


async def test_a_kind_word_the_model_ignored_is_saved(
    browser_page: Page, test_file: Caller
) -> None:
    """The checker puts it back, so the file must have it."""
    await browser_page.set_content(SAVE)
    act = with_cache(Scripted(browser_page, reading("click", "Save")).act(), "act", "record")
    await act.run("click the Save button", caller=test_file)
    assert 'means: click button "Save"' in CACHE.read_text()


async def test_a_moved_sentence_is_not_read_again(
    browser_page: Page, tmp_path: Path, test_file: Caller
) -> None:
    """Its meaning and its choice are copied to the file it is in now."""
    await browser_page.set_content(TWO)
    act = Scripted(browser_page, reading("click", "Save"), pick=SECOND).act()
    await with_cache(act, "act", "record").run("click Save", caller=test_file)
    (tmp_path / "flow.py").touch()
    moved = Caller(str(tmp_path / "flow.py"), 1, "flow")
    scripted = Scripted(browser_page, reading("click", "Other"), pick={**SECOND, "group": None})
    await with_cache(scripted.act(), "act", "record").run("click Save", caller=moved)
    assert scripted.pick_prompts == []
    assert Path("cache/flow.yaml").read_text() == CACHE.read_text()


async def test_a_choice_is_used_again_on_the_same_page(
    browser_page: Page, test_file: Caller
) -> None:
    """With no model, and only while the matches are the same."""
    await browser_page.set_content(TWO)
    scripted = Scripted(browser_page, reading("click", "Save"), pick=SECOND)
    act = with_cache(scripted.act(), "act", "record")
    assert (await act.run("click Save", caller=test_file)).how == "picker"
    assert "under" in CACHE.read_text() and "Rewards" in CACHE.read_text()
    await browser_page.evaluate("window.clicked = null")

    strict = with_cache(Scripted(browser_page).act(seconds=0.2), "act", "strict")
    assert (await strict.run("click Save", caller=test_file)).how == "saved"
    assert await clicked(browser_page) == "rewards"


async def test_a_page_that_differs_is_asked_about_again(
    browser_page: Page, test_file: Caller
) -> None:
    """An old choice is never applied to new matches."""
    scripted = Scripted(browser_page, reading("click", "Save"), pick=SECOND)
    act = scripted.act(seconds=0.3)
    await browser_page.set_content(TWO)
    await with_cache(act, "act", "record").run("click Save", caller=test_file)
    before = CACHE.read_text()
    await browser_page.set_content(TWO.replace("Address", "Employer"))

    with pytest.raises(AmbiguousError, match="strict"):
        await with_cache(act, "act", "strict").run("click Save", caller=test_file)
    with pytest.warns(CacheWarning, match="not the ones saved") as caught:
        await with_cache(act, "act", "locked").run("click Save", caller=test_file)
    # The author's line, so that the report leads there.
    assert (caught[0].filename, caught[0].lineno) == (test_file.path, 7)
    assert CACHE.read_text() == before and len(scripted.pick_prompts) == 2

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        await with_cache(act, "act", "record").run("click Save", caller=test_file)
        await with_cache(act, "act", "strict").run("click Save", caller=test_file)
    assert CACHE.read_text().count("candidate: c2") == 2 and len(scripted.pick_prompts) == 3


async def test_a_choice_is_saved_for_a_check(browser_page: Page, test_file: Caller) -> None:
    """Every kind of step chooses in the same way."""
    await browser_page.set_content(TWO)
    scripted = Scripted(browser_page, reading("enabled", "Save"), pick=SECOND)
    check = with_cache(scripted.expect(seconds=3), "condition", "record")
    await check.run("Save is enabled", caller=test_file)
    result = await check.run("Save is enabled", caller=test_file)
    assert result.how == "saved" and len(scripted.pick_prompts) == 1


async def test_values_are_never_saved(browser_page: Page, test_file: Caller) -> None:
    """Not even one that is part of the chosen element's name."""
    await browser_page.set_content(TWO.replace(">Save<", ">Pay Ada Lovelace<"))
    scripted = Scripted(browser_page, reading("click", "Pay {name}"), pick=SECOND)
    act = with_cache(scripted.act(), "act", "record")
    await act.run("click Pay {name}", values={"name": "Ada Lovelace"}, caller=test_file)
    saved = CACHE.read_text()
    assert 'button "Pay {name}"' in saved and "Lovelace" not in saved


@pytest.mark.parametrize(("ci", "mode"), [("", "record"), ("false", "record"), ("1", "locked")])
def test_the_default_mode_is_locked_in_ci(
    monkeypatch: pytest.MonkeyPatch, ci: str, mode: str
) -> None:
    """A build never runs a sentence whose meaning nobody has seen."""
    monkeypatch.setenv("CI", ci)
    assert CacheSettings.load().mode == mode
    # One that is set wins.
    monkeypatch.setenv("PLAINWRIGHT_CACHE", "off")
    assert CacheSettings.load().mode == "off"


def test_an_unknown_mode_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """A typing mistake must not quietly turn the cache off."""
    monkeypatch.setenv("PLAINWRIGHT_CACHE", "lock")
    with pytest.raises(ValueError, match="lock"):
        CacheSettings.load()


async def test_the_entry_point_uses_the_file_of_the_test(browser_page: Page) -> None:
    """Every kind of step looks beside the file its sentence is written in."""
    settings = LlmSettings(model="test")
    ui = Plainwright(browser_page, settings=settings, cache=CacheSettings("locked", Path("c")))
    for step in (ui.act, ui.wait, ui.expect, ui.extract):
        with pytest.raises(CacheError, match="test_sentence_cache.yaml"):
            await step("click Save")


async def test_strict_needs_no_model(browser_page: Page) -> None:
    """So a build can run without a key."""
    ui = Plainwright(browser_page, cache=CacheSettings("strict", Path("c")))
    with pytest.raises(CacheError):
        await ui.act("click Save")
