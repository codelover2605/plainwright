"""The fixtures that pytest offers to every test once plainwright is installed.

pytest finds fixtures as functions in a module, so this file is the one exception to the rules that
source code has no module-level functions and no ``yield``.
"""

from __future__ import annotations

import inspect
import warnings
from collections.abc import AsyncIterator, Callable, Generator
from typing import TYPE_CHECKING, Any

import pytest

try:
    from pytest_asyncio import fixture as async_fixture
except ImportError:
    # Tests that do not use plainwright must still run.
    def async_fixture(function: Callable[..., Any]) -> Any:
        """A fixture of the same name that says what to install."""

        @pytest.fixture(name=function.__name__)
        def missing() -> None:
            """Fail before the test starts."""
            pytest.fail("Install plainwright[pytest] to use this fixture.", pytrace=False)

        return missing


if TYPE_CHECKING:
    from plainwright import Plainwright


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """List healed steps at the end of the run, and leave out a notice about a setting.

    pytest-asyncio asks every project to say how long an async fixture's event loop lives. For ``ui``
    both answers mean the same, so nobody should have to set it before a first test.
    """
    warnings.filterwarnings(
        "ignore", message='The configuration option "asyncio_default_fixture_loop_scope" is unset'
    )
    from plainwright.testing.healed_report import HealedReport

    config.pluginmanager.register(HealedReport(), "plainwright-healed-report")


@pytest.hookimpl(wrapper=True, trylast=True)
def pytest_pycollect_makeitem(collector: pytest.Collector) -> Generator[None, Any, Any]:
    """Let plain ``pytest`` run an async test that uses ``ui``, with nothing to configure.

    pytest-asyncio runs only the tests that have its marker, unless a project sets
    ``asyncio_mode = auto``. ``trylast`` puts the marker on before pytest-asyncio looks for it.
    Tests that do not use ``ui`` are left as they are.
    """
    made = yield
    if not collector.config.pluginmanager.hasplugin("asyncio"):
        return made
    for item in made if isinstance(made, list) else [made]:
        if (
            isinstance(item, pytest.Function)
            and "ui" in item.fixturenames
            and inspect.iscoroutinefunction(item.obj)
            and not any(item.get_closest_marker(name) for name in ("asyncio", "anyio"))
        ):
            item.add_marker("asyncio")
    return made


@pytest.fixture
def plainwright_options() -> dict[str, Any]:
    """Options for ``Plainwright``, such as ``{"wait_seconds": 60}``.

    Define a fixture of this name in ``conftest.py`` to set them for every test beside it.
    """
    return {}


@async_fixture
async def ui(plainwright_options: dict[str, Any]) -> AsyncIterator[Plainwright]:
    """Runs plain-English steps in a new browser, closed when the test ends."""
    # Imported here, so that a run which uses no fixture of ours does not wait for it.
    from plainwright import Plainwright
    from plainwright.playwright import PlaywrightManager
    from plainwright.testing.await_checker import AwaitChecker

    async with PlaywrightManager() as browser:
        steps = Plainwright(browser.page, **plainwright_options)
        checker = AwaitChecker(steps)
        yield steps
    if missed := checker.never_run():
        listed = "\n".join(f"  {step}" for step in missed)
        pytest.fail(f"These steps never ran. Write await before each one:\n{listed}", pytrace=False)
