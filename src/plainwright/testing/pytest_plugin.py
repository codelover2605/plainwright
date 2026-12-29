"""The fixtures that pytest offers to every test once plainwright is installed.

pytest finds fixtures as functions in a module, so this file is the one exception to the rules that
source code has no module-level functions and no ``yield``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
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


def pytest_configure(config: pytest.Config) -> None:
    """List healed steps at the end of the run."""
    from plainwright.testing.healed_report import HealedReport

    config.pluginmanager.register(HealedReport(), "plainwright-healed-report")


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
