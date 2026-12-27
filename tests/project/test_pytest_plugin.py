"""The ``ui`` fixture, used the way another project would use it."""

from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

# Read before pytester replaces it. On Linux and macOS, Playwright keeps its browsers there.
HOME = str(Path.home())

READINGS = """\
- kind: act
  sentence: click Save
  readings: [{asked_by: [click], action: click, target: {text: Save}}]
  recorded: {model: m, prompt: 11}
- kind: condition
  sentence: Saved is displayed
  readings: [{asked_by: [is displayed], action: visible, target: {text: Saved}}]
  recorded: {model: m, prompt: 7}
"""
PAGE = """<button onclick="this.after('Saved')">Save</button>"""


@pytest.fixture
def project(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch) -> pytest.Pytester:
    """An empty project whose sentences are already read, so no model is asked."""
    monkeypatch.setenv("LLM_MODEL", "openai:none")
    monkeypatch.setenv("OPENAI_API_KEY", "none")
    monkeypatch.setenv("PLAINWRIGHT_READINGS", "locked")
    monkeypatch.setenv("HOME", HOME)
    pytester.makeini("[pytest]\nasyncio_mode = auto\n")
    (pytester.path / "plainwright-readings.yaml").write_text(READINGS)
    return pytester


def test_a_test_needs_only_the_fixture(project: pytest.Pytester) -> None:
    """No imports and no browser code. Each test starts with a new browser."""
    project.makepyfile(f"""
        async def test_save(ui):
            await ui.page.set_content({PAGE!r})
            await ui.act("click Save")
            await ui.expect("Saved is displayed")

        async def test_starts_clean(ui):
            assert ui.page.url == "about:blank"
    """)
    project.runpytest_subprocess().assert_outcomes(passed=2)


def test_a_step_without_await_is_reported(project: pytest.Pytester) -> None:
    """It would otherwise pass, having checked nothing."""
    project.makepyfile(f"""
        async def test_forgot(ui):
            await ui.page.set_content({PAGE!r})
            await ui.act("click Save")
            ui.expect("Order is paid")
            kept = ui.wait("Order is sent", seconds=1)
    """)
    result = project.runpytest_subprocess()
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(
        ["*never ran. Write await*", "*ui.expect('Order is paid')", "*ui.wait('Order is sent')"]
    )
    assert "click Save" not in result.stdout.str()
    assert result.ret == pytest.ExitCode.TESTS_FAILED


def test_options_come_from_conftest(project: pytest.Pytester) -> None:
    """And a failed step still says what went wrong."""
    project.makeconftest("""
        import pytest

        @pytest.fixture
        def plainwright_options():
            return {"assert_seconds": 0.2, "failures_path": "failures"}
    """)
    project.makepyfile("""
        async def test_fails(ui):
            await ui.expect("Saved is displayed")
    """)
    result = project.runpytest_subprocess()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*Assertion failed: 'Saved is displayed'*", "*Saved in failures*"])
    assert list(Path(project.path).glob("failures/*/screenshot.png"))


def test_a_project_without_pytest_asyncio_can_still_run_pytest(project: pytest.Pytester) -> None:
    """Installing plainwright must not break the tests that do not use it."""
    project.makeini("")
    project.makepyfile(
        pytest_asyncio="raise ImportError('not installed')",
        test_it="def test_plain(): pass\n\nasync def test_steps(ui): pass\n",
    )
    result = project.runpytest_subprocess("-p", "no:asyncio")
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(["*Install plainwright[[]pytest]*"])
