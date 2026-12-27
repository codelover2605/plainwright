import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, open_page, reading
from plainwright.errors import AmbiguousError, AssertionFailedError, InstructionError


@pytest.mark.parametrize(
    ("sentence", "step"),
    [
        ("Save is displayed", reading("visible", "Save")),
        ("Balance is 40 pounds is shown", reading("visible", "Balance is 40 pounds")),
        ("Cancel is gone", reading("hidden", "Cancel")),
        ("Save is enabled", reading("enabled", "Save")),
        ("Delete is disabled", reading("disabled", "Delete")),
        ("Subscribed is ticked", reading("checked", "Subscribed")),
        ("Marketing is not ticked", reading("unchecked", "Marketing")),
        ("Name is Ada Lovelace", reading("has_value", "Name", value="Ada Lovelace")),
        ("Title is Ms", reading("has_value", "Title", value="Ms")),
        ("Name contains Love", reading("contains", "Name", value="Love")),
    ],
)
async def test_a_true_condition_passes(browser_page: Page, sentence: str, step: dict) -> None:
    """Each condition is judged from the live page."""
    await open_page(browser_page, "status")
    result = await Scripted(browser_page, step).expect().run(sentence)
    assert result.sentence == sentence
    assert result.actual


@pytest.mark.parametrize(
    ("sentence", "step", "found"),
    [
        ("Cancel is displayed", reading("visible", "Cancel"), "nothing matches"),
        ("Save is gone", reading("hidden", "Save"), "is on screen"),
        ("Delete is enabled", reading("enabled", "Delete"), "is disabled"),
        ("Marketing is ticked", reading("checked", "Marketing"), "is unchecked"),
        ("Name is Ada", reading("has_value", "Name", value="Ada"), "shows 'Ada  Lovelace'"),
        ("Name contains love", reading("contains", "Name", value="love"), "shows"),
        ("Save is ticked", reading("checked", "Save"), "could not be read"),
        ("Phone is Ada", reading("has_value", "Phone", value="Ada"), "nothing matches"),
    ],
)
async def test_a_false_condition_fails_and_says_what_was_there(
    browser_page: Page, sentence: str, step: dict, found: str
) -> None:
    """A failure is an AssertionError that shows what the page had."""
    await open_page(browser_page, "status")
    with pytest.raises(AssertionFailedError, match=found) as error:
        await Scripted(browser_page, step).expect(seconds=0.2).run(sentence)
    assert isinstance(error.value, AssertionError)


async def test_several_matches_need_no_model_for_presence(browser_page: Page) -> None:
    """Whether something is shown does not depend on which match is meant."""
    await open_page(browser_page, "applicants")
    scripted = Scripted(browser_page, reading("visible", "First Name"))
    result = await scripted.expect().run("First Name is displayed")
    assert "is on screen" in result.actual


async def test_a_state_of_one_of_several_matches_is_never_guessed(browser_page: Page) -> None:
    """Without a picker, three First Name fields are ambiguous."""
    await open_page(browser_page, "applicants")
    scripted = Scripted(browser_page, reading("enabled", "First Name"))
    with pytest.raises(AmbiguousError):
        await scripted.expect().run("First Name is enabled")


async def test_the_picker_is_asked_once_and_never_sees_the_expected_value(
    browser_page: Page,
) -> None:
    """Polling reuses the choice, and the model cannot pick by the value it should check."""
    await open_page(browser_page, "applicants")
    scripted = Scripted(
        browser_page,
        reading("has_value", "First Name", value="Zed"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    with pytest.raises(AssertionFailedError):
        await scripted.expect(seconds=0.6).run("First Name is Zed")
    assert len(scripted.pick_prompts) == 1
    assert "Zed" not in scripted.pick_prompts[0]


async def test_a_condition_value_must_be_the_authors(browser_page: Page) -> None:
    """A model that changes the expected value is caught before anything is checked."""
    await open_page(browser_page, "status")
    scripted = Scripted(browser_page, reading("has_value", "Name", value="Ada Lovelace"))
    with pytest.raises(InstructionError, match="did not give a usable reading"):
        await scripted.expect().run("Name is ada lovelace")


async def test_elements_that_differ_only_by_a_hidden_state_are_never_guessed(
    browser_page: Page,
) -> None:
    """The model is not shown states here, so to it the two buttons are the same."""
    await browser_page.set_content(
        "<main><button>Save</button><button disabled>Save</button></main>"
    )
    scripted = Scripted(
        browser_page,
        reading("enabled", "Save"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    with pytest.raises(AmbiguousError, match="nothing tells them apart"):
        await scripted.expect().run("Save is enabled")
    assert not scripted.pick_prompts


async def test_the_picker_is_not_told_the_condition_or_the_states(browser_page: Page) -> None:
    """Otherwise it would choose the button that makes "is disabled" true."""
    await browser_page.set_content(
        '<section aria-label="A"><button disabled>Save</button></section>'
        '<section aria-label="B"><button>Save</button></section>'
    )
    pick = {"group": "g1", "candidate_id": "c2", "reason": ""}
    scripted = Scripted(browser_page, reading("disabled", "Save"), pick=pick)
    with pytest.raises(AssertionFailedError):
        await scripted.expect().run("Save is disabled")
    prompt = scripted.pick_prompts[0]
    assert "disabled" not in prompt


async def test_an_option_that_cannot_be_reached_says_so(browser_page: Page) -> None:
    """It fails with a reason rather than a time out or a claim that the page kept changing."""
    await browser_page.set_content(
        "<label for='t'>Title</label><select id='t'><option selected>Ms</option></select><p>Ms</p>"
    )
    scripted = Scripted(
        browser_page,
        reading("checked", "Ms"),
        pick={"group": "g1", "candidate_id": "c1", "reason": ""},
    )
    with pytest.raises(AssertionFailedError) as error:
        await scripted.expect(seconds=1).run("Ms is ticked")
    assert "kept changing" not in str(error.value)
    assert len(scripted.pick_prompts) <= 1


async def test_a_typo_in_an_assert_shows_the_nearest_labels(browser_page: Page) -> None:
    """The author is told what the page does have."""
    await browser_page.set_content("<button>Save draft</button>")
    step = Scripted(browser_page, reading("enabled", "Save drfat")).expect(seconds=0.2)
    with pytest.raises(AssertionFailedError, match="Save draft"):
        await step.run("Save drfat is enabled")


@pytest.mark.parametrize(
    ("style", "is_shown"),
    [("", True), ("display:none", False), ("opacity:0", False), ("visibility:hidden", False)],
)
async def test_an_element_with_no_box_is_seen_when_its_words_are(
    browser_page: Page, style: str, is_shown: bool
) -> None:
    """``display: contents`` draws nothing itself, as with the slots of a web component."""
    await browser_page.set_content(
        f"""<div style="{style}"><span role="note" style="display:contents">Delivered</span></div>"""
    )
    expect = Scripted(browser_page, reading("visible", "Delivered")).expect()
    if is_shown:
        await expect.run("Delivered is displayed")
        return
    with pytest.raises(AssertionFailedError):
        await expect.run("Delivered is displayed")


async def test_words_put_in_a_slot_are_seen(browser_page: Page) -> None:
    """The words belong to the page, and the slot that shows them to the component."""
    await browser_page.set_content("<my-tag>Delivered</my-tag>")
    await browser_page.evaluate(
        """() => { document.querySelector('my-tag').attachShadow({mode: 'open'}).innerHTML =
          '<p><slot></slot></p>'; }"""
    )
    await Scripted(browser_page, reading("visible", "Delivered")).expect().run("Delivered is shown")


async def test_a_value_beside_its_label_is_checked(browser_page: Page) -> None:
    """The value decides, and a wrong one fails."""
    await browser_page.set_content("<div><p>Status</p><p>Delivered</p></div>")
    good = reading("has_value", "Status", value="Delivered")
    await Scripted(browser_page, good).expect().run("Status is Delivered")
    bad = reading("has_value", "Status", value="Cancelled")
    with pytest.raises(AssertionFailedError):
        await Scripted(browser_page, bad).expect().run("Status is Cancelled")
