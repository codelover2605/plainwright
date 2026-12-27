"""A failed step leaves a screenshot and a trace, without the secrets."""

import json
import logging
from pathlib import Path
from urllib.parse import quote, quote_plus
from zipfile import ZipFile

import pytest
from playwright.async_api import Page, Route

from executor_helpers import Scripted, reading
from plainwright import Plainwright
from plainwright.engine.cache import CacheSettings
from plainwright.engine.executors.shared import FailureRecorder, StepLog, TraceCleaner
from plainwright.errors import AssertionFailedError, PlainwrightError
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger

SECRET = 'S3cret! "q" \\ é&9'


async def fail(page: Page, recorder: FailureRecorder, log: StepLog | None = None) -> Exception:
    """Run a step that fails, and return its error."""
    step = Scripted(page, reading("visible", "Welcome")).expect()
    step.failures, step.log = recorder, log
    with pytest.raises(AssertionFailedError) as caught:
        await step.run("Welcome is displayed")
    return caught.value


def text_of(trace: Path) -> str:
    """Everything in the trace that is text."""
    with ZipFile(trace) as files:
        return "\n".join(files.read(name).decode("utf-8", "ignore") for name in files.namelist())


async def test_a_failed_step_leaves_a_screenshot_and_a_trace(
    browser_page: Page, tmp_path: Path
) -> None:
    """The error and the log say where they are."""
    await browser_page.set_content("<button>Save</button>")
    log = StepLog(tmp_path / "steps.jsonl", UsageLedger())
    error = await fail(browser_page, FailureRecorder(browser_page, tmp_path / "failures"), log)
    [folder] = (tmp_path / "failures").iterdir()
    assert "welcome-is-displayed" in folder.name
    assert (folder / "screenshot.png").read_bytes().startswith(b"\x89PNG")
    assert '"type": "after"' in text_of(folder / "trace.zip")
    assert error.__notes__ == ['Understood as: visible, for "Welcome"', f"Saved in {folder}"]
    assert json.loads((tmp_path / "steps.jsonl").read_text())["notes"] == error.__notes__


async def test_a_step_that_passes_leaves_nothing(browser_page: Page, tmp_path: Path) -> None:
    """Not even an empty folder."""
    await browser_page.set_content("<button>Save</button>")
    step = Scripted(browser_page, reading("visible", "Save")).expect()
    step.failures = FailureRecorder(browser_page, tmp_path / "failures")
    await step.run("Save is displayed")
    assert not (tmp_path / "failures").exists()


async def test_a_secret_is_not_in_the_trace(browser_page: Page, tmp_path: Path) -> None:
    """Typed, shown, and sent both as a form and as JSON."""
    form = (
        "<form method=post action=/login><label>Password <input name=p></label><button>Go</button>"
        "</form>"
    )

    async def answer(route: Route) -> None:
        """Serve the form, whatever is asked for."""
        await route.fulfill(body=form, content_type="text/html")

    await browser_page.route("**/*", answer)
    await browser_page.goto("http://shop.test/")
    recorder = FailureRecorder(browser_page, tmp_path / "failures")
    act = Scripted(browser_page, reading("type", "Password", value="{pw}")).act()
    act.failures = recorder
    await act.run("type {pw} into Password", values={"pw": SECRET})
    await browser_page.evaluate("v => fetch('/a', {method: 'POST', body: v})", json.dumps(SECRET))
    await browser_page.get_by_role("button").click()
    await fail(browser_page, recorder)
    [trace] = (tmp_path / "failures").rglob("trace.zip")
    text = text_of(trace)
    assert "S3cret" not in text and "{pw}" in text
    assert "/login" in text


def test_a_page_in_an_older_encoding_is_cleaned_too(tmp_path: Path) -> None:
    """It is not UTF-8, and nothing else in it may change."""
    source, target = tmp_path / "a.zip", tmp_path / "b.zip"
    with ZipFile(source, "w") as files:
        files.writestr("resources/page.html", "<p>\xa35 for caf\xe9 9</p>".encode("latin-1"))
    TraceCleaner({"caf\xe9 9": "pw"}).clean(source, target)
    with ZipFile(target) as files:
        assert files.read("resources/page.html") == "<p>\xa35 for {pw}</p>".encode("latin-1")


@pytest.mark.parametrize("secret", ["991", "abc", "pass@123", "café au lait", "a\nb\tc", "5%+x"])
def test_the_cleaner_knows_every_spelling_and_keeps_the_links(tmp_path: Path, secret: str) -> None:
    """A number may also be part of a time, a call or a file name, which must not change."""
    link = {"callId": "call@991", "sha1": "abc991" + "0" * 34, "startTime": 991.5}
    texts = [secret, json.dumps(secret), json.dumps({"v": json.dumps(secret)}), quote(secret)]
    line = {**link, "params": {"value": secret}, "seen": [*texts, quote_plus(secret)]}
    source, target = tmp_path / "a.zip", tmp_path / "b.zip"
    with ZipFile(source, "w") as files:
        files.writestr("trace.trace", json.dumps(line) + "\n")
        files.writestr("resources/x.png", b"\x89PNG" + secret.encode())
    TraceCleaner({secret: "id"}).clean(source, target)
    with ZipFile(target) as files:
        cleaned = json.loads(files.read("trace.trace"))
        assert files.read("resources/x.png") == b"\x89PNG" + secret.encode()
    assert {key: cleaned[key] for key in link} == link
    assert cleaned["params"] == {"value": "{id}"}
    assert all("{id}" in text for text in cleaned["seen"])


async def test_every_failure_has_a_trace_and_pages_share_it(
    browser_page: Page, tmp_path: Path
) -> None:
    """One browser context has one trace, whichever page the step ran on."""
    context = await browser_page.context.browser.new_context()
    first, second = await context.new_page(), await context.new_page()
    for page in (first, second, first):
        await fail(page, FailureRecorder(page, tmp_path / "failures"))
    assert len(list((tmp_path / "failures").rglob("trace.zip"))) == 3


async def test_an_author_s_own_trace_is_left_alone(
    browser_page: Page, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """There is still a screenshot, and one warning."""
    await browser_page.context.tracing.start(snapshots=True)
    recorder = FailureRecorder(browser_page, tmp_path / "failures")
    with caplog.at_level(logging.WARNING):
        await fail(browser_page, recorder)
        await fail(browser_page, recorder)
    assert len(list((tmp_path / "failures").rglob("screenshot.png"))) == 2
    assert not list((tmp_path / "failures").rglob("trace.zip"))
    assert caplog.text.count("will have no trace") == 1
    await browser_page.context.tracing.stop(path=tmp_path / "own.zip")
    assert (tmp_path / "own.zip").is_file()


async def test_a_folder_that_cannot_be_used_does_not_change_the_error(
    browser_page: Page, tmp_path: Path
) -> None:
    """The path here is a file. The step's own error is what the author must see."""
    (tmp_path / "failures").write_text("")
    error = await fail(browser_page, FailureRecorder(browser_page, tmp_path / "failures"))
    assert error.__notes__ == ['Understood as: visible, for "Welcome"']


async def test_a_closed_page_does_not_change_the_error(browser_page: Page, tmp_path: Path) -> None:
    """There is no screenshot, but the trace shows what led to it."""
    context = await browser_page.context.browser.new_context()
    page = await context.new_page()
    recorder = FailureRecorder(page, tmp_path / "failures")
    step = Scripted(page, reading("click", "Save")).act()
    step.failures = recorder
    await page.close()
    with pytest.raises(PlainwrightError):
        await step.run("click Save")
    assert len(list((tmp_path / "failures").rglob("trace.zip"))) == 1


async def test_the_folder_comes_from_the_environment(
    browser_page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every kind of step uses it."""
    monkeypatch.setenv("PLAINWRIGHT_FAILURES", "failures")
    ui = Plainwright(
        browser_page,
        settings=LlmSettings(model="test"),
        cache=CacheSettings("locked", tmp_path / "none"),
    )
    for step in (ui.act, ui.wait, ui.expect, ui.extract):
        with pytest.raises(PlainwrightError):
            await step("click Save")
    assert len(list((tmp_path / "failures").iterdir())) == 4
