"""When the page does not use the author's words, its own name for the element is saved."""

from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright.engine.cache import CacheFile, CacheFolder, CacheMode, Caller, SentenceCache
from plainwright.engine.executors.shared import Executor
from plainwright.engine.resolve.choose.llm_candidate_picker import LlmCandidatePicker
from plainwright.errors import (
    ActionError,
    AssertionFailedError,
    CacheWarning,
    ExtractError,
    HealedWarning,
    ModelUnavailableError,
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


@pytest.fixture
async def renamed(browser_page: Page, test_file: Caller) -> Page:
    """The sentence was saved while the page said Postcode. Now the page says Zip code."""
    await browser_page.set_content(FORM.replace("Zip code", "Postcode"))
    act = with_cache(Scripted(browser_page, POSTCODE).act(), "record")
    await act.run(SENTENCE, caller=test_file)
    await browser_page.set_content(FORM)
    return browser_page


async def test_a_build_heals_a_renamed_control(renamed: Page, test_file: Caller) -> None:
    """The step goes on, a person is told, and the cache is as it was."""
    saved = CACHE.read_text()
    scripted = Scripted(renamed, POSTCODE, name=ZIP)
    with pytest.warns(HealedWarning, match='found field "Zip code", and the step went on') as told:
        await with_cache(scripted.act(seconds=0.2), "locked").run(SENTENCE, caller=test_file)
    assert (told[0].filename, told[0].lineno) == (test_file.path, 7)
    assert await renamed.input_value("#zip") == "ME4"
    assert len(scripted.name_prompts) == 1
    assert CACHE.read_text() == saved


async def test_a_control_can_be_renamed_again(browser_page: Page, test_file: Caller) -> None:
    """The name that was found before is no longer there either."""
    await browser_page.set_content(FORM)
    scripted = Scripted(browser_page, POSTCODE, name=ZIP)
    act = with_cache(scripted.act(seconds=0.2), "record")
    with pytest.warns(HealedWarning):
        await act.run(SENTENCE, caller=test_file)
    await browser_page.set_content(FORM.replace("Zip code", "Postal code"))
    act = with_cache(scripted.act(seconds=0.2), "locked")
    with pytest.warns(HealedWarning, match="Postal code"):
        await act.run(SENTENCE, caller=test_file)
    assert await browser_page.input_value("#zip") == "ME4"


async def test_strict_never_asks(renamed: Page, test_file: Caller) -> None:
    """A build that must not use a model fails instead."""
    scripted = Scripted(renamed, POSTCODE, name=ZIP)
    with pytest.raises(NotFoundError, match="Postcode"):
        await with_cache(scripted.act(seconds=0.2), "strict").run(SENTENCE, caller=test_file)
    assert scripted.name_prompts == []


async def test_a_build_fails_when_nothing_is_the_same_thing(
    renamed: Page, test_file: Caller
) -> None:
    """A control that was taken away is a fault, and not a new name."""
    scripted = Scripted(renamed, POSTCODE, name=NOTHING)
    with pytest.raises(NotFoundError, match="Postcode"):
        await with_cache(scripted.act(seconds=0.2), "locked").run(SENTENCE, caller=test_file)
    assert await renamed.input_value("#zip") == ""


async def test_the_missing_control_is_reported_when_the_model_is_down(
    renamed: Page, test_file: Caller, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The author must not be sent to look at the network when the page has changed."""

    async def down(*_: object) -> None:
        """No answer."""
        raise ModelUnavailableError("no network")

    monkeypatch.setattr(LlmCandidatePicker, "pick", down)
    scripted = Scripted(renamed, POSTCODE, name=ZIP)
    with pytest.raises(NotFoundError, match="Postcode") as caught:
        await with_cache(scripted.act(seconds=0.2), "locked").run(SENTENCE, caller=test_file)
    assert any("no network" in note for note in caught.value.__notes__)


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


@pytest.mark.parametrize("mode", ["record", "locked"])
async def test_a_check_never_asks(browser_page: Page, test_file: Caller, mode: CacheMode) -> None:
    """Something that is missing may be the very fault that the test is there to find."""
    there = FORM.replace("Zip code", "Postcode").replace("id=zip", "id=zip value=ME4")
    steps = (
        ("condition", reading("enabled", "Postcode"), "Postcode is enabled"),
        ("extract", reading("read", "Postcode"), "get the Postcode"),
    )
    for kind, step, sentence in steps:
        for page, using in ((there, "record"), (FORM, mode)):
            await browser_page.set_content(page)
            scripted = Scripted(browser_page, step, name=ZIP)
            executor = scripted.expect(seconds=0.2) if kind == "condition" else scripted.extract()
            run = with_cache(executor, using, kind).run(sentence, seconds=0.2, caller=test_file)
            if page == there:
                await run
                continue
            with pytest.raises((AssertionFailedError, NotFoundError, ExtractError)):
                await run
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
