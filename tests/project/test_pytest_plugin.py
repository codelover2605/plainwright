"""The ``ui`` fixture, used the way another project would use it."""

from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

# Read before pytester replaces it. On Linux and macOS, Playwright keeps its browsers there.
HOME = str(Path.home())

READINGS = """\
- act: click Save
  means: click "Save"
- condition: Saved is displayed
  means: visible "Saved"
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
    act, condition = READINGS.split("- condition:")
    (cache / "flows").mkdir()
    (cache / "flows" / "saving.yaml").write_text(act)
    for name in ("test_one", "test_two"):
        (cache / f"{name}.yaml").write_text("- condition:" + condition)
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


def test_healed_steps_are_listed_at_the_end(project: pytest.Pytester) -> None:
    """The tests pass, so nobody would look for the warning. A shared step is listed once."""
    project.makepyfile("""
        import warnings
        import pytest
        from plainwright.errors import CacheWarning, HealedWarning

        @pytest.mark.parametrize("number", [1, 2])
        def test_order(number):
            warnings.warn_explicit("It found 'Sign in'", HealedWarning, "flows/shop.py", 7)

        def test_other():
            warnings.warn("something else", CacheWarning)
    """)
    result = project.runpytest_subprocess()
    result.assert_outcomes(passed=3, warnings=3)
    result.stdout.fnmatch_lines(
        ["*plainwright healed 1 step(s)*", "flows/shop.py:7", "  It found 'Sign in'"]
    )
    result.stdout.fnmatch_lines(["  Used by: *test_order?1?, *test_order?2?"])


def test_a_build_can_fail_on_a_healed_step(project: pytest.Pytester) -> None:
    """With the option that the CI guide gives."""
    project.makepyfile("""
        import warnings
        from plainwright.errors import HealedWarning

        def test_order():
            warnings.warn("It found 'Sign in'", HealedWarning)
    """)
    result = project.runpytest_subprocess("-W", "error::plainwright.errors.HealedWarning")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*It found 'Sign in'*"])


def test_nothing_is_listed_when_nothing_was_healed(project: pytest.Pytester) -> None:
    """The usual run says nothing about it."""
    project.makepyfile("def test_plain(): pass")
    project.runpytest_subprocess().stdout.no_fnmatch_line("*plainwright healed*")
