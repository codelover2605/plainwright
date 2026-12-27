import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, open_page, reading
from plainwright import Plainwright
from plainwright.errors import ActionError, AmbiguousError, NotFoundError
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger


async def test_click_reports_what_it_did(browser_page: Page) -> None:
    """A click does what the sentence says, and the result says which element it was."""
    await open_page(browser_page, "shop")
    act = Scripted(browser_page, reading("click", "Login")).act()
    result = await act.run("click Login")
    assert await browser_page.text_content("#status") == "Logged in as "
    assert result.element == 'button "Login"'
    assert result.how == "only-match"
    assert result.reading_rank == 1
    assert result.rounds == 1
    assert result.rejected == ()


async def test_type_fills_the_field(browser_page: Page) -> None:
    """Typing replaces whatever the field held."""
    await open_page(browser_page, "shop")
    await browser_page.fill("#user", "old")
    act = Scripted(browser_page, reading("type", "Username", value="Ada")).act()
    await act.run("type Ada into Username")
    assert await browser_page.input_value("#user") == "Ada"


async def test_select_chooses_the_option_by_its_text(browser_page: Page) -> None:
    """The option is found by what the page shows, not by position."""
    await open_page(browser_page, "shop")
    act = Scripted(browser_page, reading("select", "Sort by", value="Price")).act()
    await act.run("select Price in Sort by")
    assert await browser_page.input_value("#sort") == "Price"


async def test_check_ticks_the_box(browser_page: Page) -> None:
    """A checkbox is ticked."""
    await open_page(browser_page, "shop")
    act = Scripted(browser_page, reading("check", "Remember me")).act()
    await act.run("check Remember me")
    assert await browser_page.is_checked("input[type=checkbox]")


async def test_a_login_in_three_steps_records_each_model_call(browser_page: Page) -> None:
    """Type, type, click: the page ends up logged in and every parse is in the ledger."""
    await open_page(browser_page, "shop")
    ledger = UsageLedger()
    steps = [
        ("type Ada into Username", reading("type", "Username", value="Ada")),
        ("type secret into Password", reading("type", "Password", value="secret")),
        ("click Login", reading("click", "Login")),
    ]
    for sentence, step in steps:
        await Scripted(browser_page, step, ledger=ledger).act().run(sentence)
    assert await browser_page.text_content("#status") == "Logged in as Ada"
    assert [call.stage for call in ledger.calls] == ["parse", "parse", "parse"]


async def test_a_later_reading_is_used_when_the_best_finds_nothing(browser_page: Page) -> None:
    """No button is called "Login button", so the reading with "button" as its kind is used."""
    await open_page(browser_page, "shop")
    with_kind = reading("click", "Login")
    with_kind["target"]["control"] = "button"
    scripted = Scripted(browser_page, reading("click", "Login button"), with_kind)
    result = await scripted.act(seconds=0.2).run("click Login button")
    assert result.reading_rank == 2
    assert await browser_page.text_content("#status") == "Logged in as "


async def test_it_waits_for_an_element_that_renders_late(browser_page: Page) -> None:
    """The page adds the button after 800 ms, and the step finds it on a later look."""
    await open_page(browser_page, "shop")
    act = Scripted(browser_page, reading("click", "Late action")).act(seconds=4.0)
    result = await act.run("click Late action")
    assert result.rounds > 1
    assert await browser_page.text_content("#status") == "late clicked"


async def test_it_stops_waiting_when_the_wait_is_over(browser_page: Page) -> None:
    """With too short a wait the step fails as not found, and says what was missing."""
    # Far later than any first look can take, so a busy machine cannot let the button appear.
    await browser_page.set_content(
        "<script>setTimeout(() => document.body.innerHTML = '<button>Late action</button>', 60000)"
        "</script>"
    )
    act = Scripted(browser_page, reading("click", "Late action")).act(seconds=0.1)
    with pytest.raises(NotFoundError, match="the target 'Late action'"):
        await act.run("click Late action")


async def test_several_matches_never_fall_through_to_another_reading(
    browser_page: Page,
) -> None:
    """Reading 1 is ambiguous. Reading 2 would match one button, but moving on would be a guess."""
    await browser_page.set_content(
        "<button>Save</button><button>Save</button><button>Save button</button>"
    )
    best = reading("click", "Save")
    best["target"]["control"] = "button"
    scripted = Scripted(browser_page, best, reading("click", "Save button"))
    with pytest.raises(AmbiguousError):
        await scripted.act(seconds=0.2).run("click Save button")


async def test_a_model_choice_between_matches_is_acted_on(browser_page: Page) -> None:
    """Two matches in the Login section: the picker names the group and candidate."""
    await open_page(browser_page, "login_register")
    act = Scripted(
        browser_page,
        reading("click", "Save", "Login"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    ).act()
    result = await act.run("click Save within Login")
    assert result.how == "picker"
    assert result.element == 'button "Save" in Login'


async def test_an_element_that_refuses_the_action_is_an_action_error(
    browser_page: Page,
) -> None:
    """A disabled button cannot be clicked, and the reason comes from the browser."""
    await open_page(browser_page, "shop")
    act = Scripted(browser_page, reading("click", "Reset")).act(action_timeout_ms=300)
    with pytest.raises(ActionError) as error:
        await act.run("click Reset")
    assert error.value.action == "click"
    assert "Timeout" in error.value.reason


async def test_selecting_in_something_that_is_not_a_select_is_an_action_error(
    browser_page: Page,
) -> None:
    """The reason says what was wrong, so a custom dropdown is easy to recognise."""
    await open_page(browser_page, "shop")
    act = Scripted(browser_page, reading("select", "Username", value="Price")).act()
    with pytest.raises(ActionError, match="select"):
        await act.run("select Price in Username")


async def test_plainwright_is_built_from_settings(
    browser_page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The entry point wires the pipeline from the settings, with an empty ledger."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    ui = Plainwright(browser_page, settings=LlmSettings(model="openai:some-model"))
    assert ui.usage.calls == []
    assert "no model calls" in ui.usage.summary()
