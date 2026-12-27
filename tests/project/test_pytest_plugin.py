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
def project(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> pytest.Pytester:
    """An empty project whose sentences are saved, with no model and no key."""
    monkeypatch.setenv("PLAINWRIGHT_CACHE", "strict")
    monkeypatch.setenv("HOME", HOME)
    pytester.makeini("[pytest]\nasyncio_mode = auto\n")
    pytester.mkdir("plainwright-cache")
    # makepyfile names its file after the test.
    (pytester.path / "plainwright-cache" / f"{request.node.name}.yaml").write_text(READINGS)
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


def test_a_flow_has_its_own_cache_file(project: pytest.Pytester) -> None:
    """Its sentences are not looked for in the files of the tests that call it."""
    cache = project.path / "plainwright-cache"
    act, condition = READINGS.split("- kind: condition")
    (cache / "flows").mkdir()
    (cache / "flows" / "saving.yaml").write_text(act)
    for name in ("test_one", "test_two"):
        (cache / f"{name}.yaml").write_text("- kind: condition" + condition)
    project.mkpydir("flows").joinpath("saving.py").write_text(
        "async def save(ui):\n    await ui.act('click Save')\n"
    )
    test = f"""
        from flows.saving import save

        async def test_saves(ui):
            await ui.page.set_content({PAGE!r})
            await save(ui)
            await ui.expect("Saved is displayed")
    """
    project.makepyfile(test_one=test, test_two=test)
    project.runpytest_subprocess("-p", "no:cacheprovider").assert_outcomes(passed=2)


def test_a_step_without_await_is_reported(project: pytest.Pytester) -> None:
    """It would otherwise pass, having checked nothing."""
    project.makepyfile(f"""
        async def test_forgot(ui):
            await ui.page.set_content({PAGE!r})
            await ui.act("click Save")
            ui.expect("Order is paid")
            kept = ui.wait("Order is sent", seconds=1)
            ui.extract("get the Total")
    """)
    result = project.runpytest_subprocess()
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(
        ["*never ran. Write await*", "*ui.expect('Order is paid')", "*ui.wait('Order is sent')"]
    )
    result.stdout.fnmatch_lines(["*ui.extract('get the Total')"])
    # The report says it all, so Python does not need to warn as well.
    result.stdout.no_fnmatch_line("*was never awaited*")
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
