from pathlib import Path

import pytest
from playwright.async_api import Page

from llm_helpers import scripted_model
from plainwright import Plainwright
from plainwright.engine.act import Act, ActionPerformer
from plainwright.engine.parser import LlmInstructionParser
from plainwright.engine.resolve import Resolver
from plainwright.engine.resolve.choose import CandidateChooser, LlmCandidatePicker
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.errors import ActionError, AmbiguousError, NotFoundError
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger

PAGES = Path(__file__).parent / "fixtures" / "pages"


def reading(action: str, target: str, *scopes: str, value: str | None = None) -> dict:
    """One reading of a sentence, as the model would answer it."""
    return {
        "action": action,
        "target": {"text": target, "control": None, "partial": False},
        "scopes": [{"text": scope, "control": None, "partial": False} for scope in scopes],
        "value": value,
    }


def build_act(
    page: Page,
    *readings: dict,
    pick: dict | None = None,
    ledger: UsageLedger | None = None,
    wait_seconds: float = 3.0,
    action_timeout_ms: int = 1000,
) -> Act:
    """An Act whose parser gives these readings and whose picker gives ``pick``, if any."""
    parse_model, _ = scripted_model({"readings": list(readings)})
    picker = None
    if pick is not None:
        pick_model, _ = scripted_model(pick)
        picker = LlmCandidatePicker(pick_model)
    resolver = Resolver(
        LlmInstructionParser(parse_model, ledger=ledger),
        CandidateChooser(picker),
        SnapshotCapturer.for_page(page, interval=0.05),
        wait_seconds=wait_seconds,
        poll_seconds=0.1,
    )
    return Act(resolver, ActionPerformer(page, timeout_ms=action_timeout_ms))


async def open_page(page: Page, name: str) -> None:
    """Load one of the fixture pages."""
    await page.set_content((PAGES / f"{name}.html").read_text(encoding="utf-8"))


async def test_click_reports_what_it_did(browser_page: Page) -> None:
    """A click does what the sentence says, and the result says which element it was."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("click", "Login"))
    result = await act.run("click Login")
    assert await browser_page.text_content("#status") == "Logged in as "
    assert result.element == 'button "Login"'
    assert result.how == "only-match"
    assert result.reading_number == 1
    assert result.rounds == 1
    assert result.rejected == ()


async def test_type_fills_the_field(browser_page: Page) -> None:
    """Typing replaces whatever the field held."""
    await open_page(browser_page, "shop")
    await browser_page.fill("#user", "old")
    act = build_act(browser_page, reading("type", "Username", value="Ada"))
    await act.run("type Ada into Username")
    assert await browser_page.input_value("#user") == "Ada"


async def test_select_chooses_the_option_by_its_text(browser_page: Page) -> None:
    """The option is found by what the page shows, not by position."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("select", "Sort by", value="Price"))
    await act.run("select Price in Sort by")
    assert await browser_page.input_value("#sort") == "Price"


async def test_check_ticks_the_box(browser_page: Page) -> None:
    """A checkbox is ticked."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("check", "Remember me"))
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
        await build_act(browser_page, step, ledger=ledger).run(sentence)
    assert await browser_page.text_content("#status") == "Logged in as Ada"
    assert [call.stage for call in ledger.calls] == ["parse", "parse", "parse"]


async def test_a_later_reading_is_used_when_the_best_finds_nothing(browser_page: Page) -> None:
    """Reading 1 names a button the page does not have, so reading 2 is acted on."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("click", "Sign in now"), reading("click", "Login"))
    result = await act.run("click Sign in now or Login")
    assert result.reading_number == 2
    assert await browser_page.text_content("#status") == "Logged in as "


async def test_it_waits_for_an_element_that_renders_late(browser_page: Page) -> None:
    """The page adds the button after 800 ms, and the step finds it on a later look."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("click", "Late action"), wait_seconds=4.0)
    result = await act.run("click Late action")
    assert result.rounds > 1
    assert await browser_page.text_content("#status") == "late clicked"


async def test_it_stops_waiting_when_the_wait_is_over(browser_page: Page) -> None:
    """With too short a wait the step fails as not found, and says what was missing."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("click", "Late action"), wait_seconds=0.1)
    with pytest.raises(NotFoundError, match="the target 'Late action'"):
        await act.run("click Late action")


async def test_several_matches_never_fall_through_to_another_reading(
    browser_page: Page,
) -> None:
    """Reading 1 is ambiguous. Reading 2 would match, but moving on would be a guess."""
    await open_page(browser_page, "login_register")
    act = build_act(browser_page, reading("click", "Save"), reading("click", "Register"))
    with pytest.raises(AmbiguousError):
        await act.run("click Save or Register")


async def test_a_model_choice_between_matches_is_acted_on(browser_page: Page) -> None:
    """Two matches in the Login section: the picker names the group and candidate."""
    await open_page(browser_page, "login_register")
    act = build_act(
        browser_page,
        reading("click", "Save", "Login"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    result = await act.run("click Save within Login")
    assert result.how == "picker"
    assert result.element == 'button "Save" in Login'


async def test_an_element_that_refuses_the_action_is_an_action_error(
    browser_page: Page,
) -> None:
    """A disabled button cannot be clicked, and the reason comes from the browser."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("click", "Reset"), action_timeout_ms=300)
    with pytest.raises(ActionError) as error:
        await act.run("click Reset")
    assert error.value.action == "click"
    assert "Timeout" in error.value.reason


async def test_selecting_in_something_that_is_not_a_select_is_an_action_error(
    browser_page: Page,
) -> None:
    """The reason says what was wrong, so a custom dropdown is easy to recognise."""
    await open_page(browser_page, "shop")
    act = build_act(browser_page, reading("select", "Username", value="Price"))
    with pytest.raises(ActionError, match="select"):
        await act.run("select Price in Username")


async def test_plainwright_is_built_from_settings(
    browser_page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The entry point wires the pipeline from the settings, with an empty ledger."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")
    pw = Plainwright(browser_page, settings=LlmSettings(model="openai:some-model"))
    assert pw.usage.calls == []
    assert "no model calls" in pw.usage.summary()
