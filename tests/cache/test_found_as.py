"""When the page does not use the author's words, its own name for the element is saved."""

from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright.engine.cache import CacheFile, CacheFolder, CacheMode, Caller, SentenceCache
from plainwright.engine.executors.shared import Executor
from plainwright.errors import (
    ActionError,
    AssertionFailedError,
    CacheWarning,
    ExtractError,
    NotFoundError,
)

FORM = """
<label>Town <input id=town></label><label>Zip code <input id=zip></label>
<button onclick="window.clicked='send'">Send</button>
"""
CACHE = Path("cache/test_it.yaml")
POSTCODE = reading("type", "Postcode", value="ME4")
POSTCODE["target"]["control"] = "field"
SENTENCE = "type ME4 into the Postcode field"
# The controls are Town, Zip code and Send.
ZIP = {"group": "g1", "candidate_id": "c2", "reason": ""}
NOTHING = {"group": None, "candidate_id": None, "reason": "none of them"}


@pytest.fixture
def test_file(tmp_path: Path) -> Caller:
    """A test in the project, with its cache in cache/test_it.yaml."""
    (tmp_path / "test_it.py").touch()
    return Caller(str(tmp_path / "test_it.py"), 7, "test_it")


def with_cache(executor: Executor, mode: CacheMode, kind: str = "act") -> Executor:
    """The executor, using the cache folder."""
    executor.cache = SentenceCache(executor._parser, CacheFolder("cache"), kind, mode)
    return executor


async def test_the_name_is_asked_for_once_and_saved(browser_page: Page, test_file: Caller) -> None:
    """The author is told, and later runs need no model."""
    await browser_page.set_content(FORM)
    scripted = Scripted(browser_page, POSTCODE, name=ZIP)
    with pytest.warns(CacheWarning, match='It found field "Zip code"') as caught:
        await with_cache(scripted.act(seconds=0.2), "record").run(SENTENCE, caller=test_file)
    assert (caught[0].filename, caught[0].lineno) == (test_file.path, 7)
    assert await browser_page.input_value("#zip") == "ME4"
    assert CACHE.read_text().split("\n\n")[1].splitlines() == [
        f"- act: {SENTENCE}",
        '  means: type "ME4" in field "Postcode"',
        '  found as: field "Zip code"',
    ]
    # All three controls were offered, and the sentence.
    assert all(word in scripted.name_prompts[0] for word in ("Town", "Zip code", "Send", SENTENCE))

    for mode in ("record", "locked", "strict"):
        await browser_page.set_content(FORM)
        again = Scripted(browser_page, POSTCODE, name=NOTHING)
        await with_cache(again.act(seconds=5), mode).run(SENTENCE, caller=test_file)
        assert await browser_page.input_value("#zip") == "ME4"
        assert again.name_prompts == []


@pytest.mark.parametrize("mode", ["locked", "strict"])
async def test_a_build_never_asks(browser_page: Page, test_file: Caller, mode: CacheMode) -> None:
    """Nobody would see the answer. A control that was renamed fails there."""
    await browser_page.set_content(FORM.replace("Zip code", "Postcode"))
    scripted = Scripted(browser_page, POSTCODE, name=ZIP)
    await with_cache(scripted.act(), "record").run(SENTENCE, caller=test_file)
    await browser_page.set_content(FORM)
    with pytest.raises(NotFoundError, match="Postcode"):
        await with_cache(scripted.act(seconds=0.2), mode).run(SENTENCE, caller=test_file)
    assert scripted.name_prompts == []


async def test_no_name_is_saved_unless_the_step_passes(
    browser_page: Page, test_file: Caller
) -> None:
    """The model does not recognise it, or names something that cannot be typed into."""
    await browser_page.set_content(FORM)
    unknown = Scripted(browser_page, POSTCODE, name=NOTHING)
    with pytest.raises(NotFoundError, match="Postcode"):
        await with_cache(unknown.act(seconds=0.2), "record").run(SENTENCE, caller=test_file)
    assert len(unknown.name_prompts) == 1
    button = Scripted(browser_page, POSTCODE, name={**ZIP, "candidate_id": "c3"})
    with pytest.raises(ActionError) as caught:
        await with_cache(button.act(seconds=0.2), "record").run(SENTENCE, caller=test_file)
    assert 'found field "Send", which is not saved' in caught.value.__notes__[1]
    assert not CACHE.exists()


async def test_the_words_of_the_author_come_first(browser_page: Page, test_file: Caller) -> None:
    """A saved name does not take the place of a control with the author's name."""
    await browser_page.set_content(FORM)
    act = with_cache(Scripted(browser_page, POSTCODE, name=ZIP).act(seconds=0.2), "record")
    with pytest.warns(CacheWarning):
        await act.run(SENTENCE, caller=test_file)
    await browser_page.set_content(FORM + "<label>Postcode <input id=new></label>")
    await act.run(SENTENCE, caller=test_file)
    assert await browser_page.input_value("#new") == "ME4"
    assert await browser_page.input_value("#zip") == ""


@pytest.mark.parametrize(
    "markup",
    [
        "<h2>Export</h2>",
        "<p>Export</p>",
        "<section aria-label=Other><button>Export</button></section>",
    ],
)
async def test_words_that_are_on_the_page_are_not_looked_for_elsewhere(
    browser_page: Page, test_file: Caller, markup: str
) -> None:
    """What is meant is there, and cannot be used. Another control must not stand in for it."""
    await browser_page.set_content(
        f"{markup}<section aria-label=Report><button>Download</button></section>"
    )
    step = reading("click", "Export", "Report")
    scripted = Scripted(browser_page, step, name={**ZIP, "candidate_id": "c1"})
    with pytest.raises(NotFoundError):
        await with_cache(scripted.act(seconds=0.2), "record").run(
            "click Export within Report", caller=test_file
        )
    assert scripted.name_prompts == []


async def test_only_what_could_be_meant_is_offered(browser_page: Page, test_file: Caller) -> None:
    """Inside the scope and of the kind named. What somebody typed is not a name."""
    await browser_page.set_content("""
        <section aria-label=Report><button onclick="window.clicked='ok'">Download</button>
        <input type=checkbox aria-label=Weekly><input style="cursor:pointer" value="typed text">
        </section><section aria-label=Other><button>Elsewhere</button></section>""")
    step = reading("click", "Export", "Report")
    step["target"]["control"] = "button"
    scripted = Scripted(browser_page, step, name={**ZIP, "candidate_id": "c1"})
    with pytest.warns(CacheWarning, match="Download"):
        await with_cache(scripted.act(seconds=0.2), "record").run(
            "click the Export button within Report", caller=test_file
        )
    assert await clicked(browser_page) == "ok"
    for unwanted in ("Weekly", "typed text", "Elsewhere"):
        assert unwanted not in scripted.name_prompts[0]


async def test_a_check_never_asks(browser_page: Page, test_file: Caller) -> None:
    """Something that is missing may be the very fault that the test is there to find."""
    await browser_page.set_content(FORM)
    scripted = Scripted(browser_page, reading("enabled", "Postcode"), name=ZIP)
    check = with_cache(scripted.expect(seconds=0.2), "record", "condition")
    with pytest.raises(AssertionFailedError):
        await check.run("Postcode is enabled", caller=test_file)
    scripted = Scripted(browser_page, reading("read", "Postcode"), name=ZIP)
    extract = with_cache(scripted.extract(), "record", "extract")
    with pytest.raises((NotFoundError, ExtractError)):
        await extract.run("get the Postcode", caller=test_file)
    assert scripted.name_prompts == []


async def test_index_never_asks(browser_page: Page, test_file: Caller) -> None:
    """It counts the matches for the author's name."""
    await browser_page.set_content(FORM)
    scripted = Scripted(browser_page, POSTCODE, name=ZIP)
    with pytest.raises(NotFoundError):
        await with_cache(scripted.act(seconds=0.2), "record").run(
            SENTENCE, index=1, caller=test_file
        )
    assert scripted.name_prompts == []


async def test_values_are_not_saved_in_a_name(browser_page: Page, test_file: Caller) -> None:
    """The placeholder is, and is filled in again."""
    page = "<button onclick='window.clicked=this.innerText'>Remove {}</button><button>x</button>"
    step = reading("click", "Delete {who}")
    for number, who in enumerate(('Ada "Countess" Lovelace', "Alan Turing")):
        await browser_page.set_content(page.format(who))
        name = {**ZIP, "candidate_id": "c1"} if number == 0 else NOTHING
        scripted = Scripted(browser_page, step, name=name)
        act = with_cache(scripted.act(seconds=0.2), "record")
        if number == 0:
            with pytest.warns(CacheWarning, match="Remove {who}"):
                await act.run("click Delete {who}", values={"who": who}, caller=test_file)
        else:
            await act.run("click Delete {who}", values={"who": who}, caller=test_file)
        assert await clicked(browser_page) == f"Remove {who}"
    assert "Lovelace" not in CACHE.read_text() and scripted.name_prompts == []


async def test_only_a_few_names_are_kept(browser_page: Page, test_file: Caller) -> None:
    """A name with a number that changes would otherwise fill the file."""
    step = reading("click", "Order")
    for number in range(CacheFile.MAX_NAMES + 1):
        await browser_page.set_content(f"<button>No {number}</button><button>Help</button>")
        scripted = Scripted(browser_page, step, name={**ZIP, "candidate_id": "c1"})
        expected = "too many" if number == CacheFile.MAX_NAMES else "It found"
        with pytest.warns(CacheWarning, match=expected):
            await with_cache(scripted.act(seconds=0.1), "record").run(
                "click Order", caller=test_file
            )
    assert CACHE.read_text().count('"No ') == CacheFile.MAX_NAMES
