"""Where plainwright reads a project's settings from.

Both the browser and the model are configured the same way, lowest priority first:
packaged defaults, then a JSON file in ``config/``, then environment variables. Environment
variables can come from the shell, from CI, or from a ``.env`` file in the project root.
This module owns the two reading steps that every settings class shares.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


class ProjectConfig:
    """Reads the ``.env`` file and the ``config/*.json`` files of the project being tested.

    The project is the working directory, which is the root of the repository that uses
    plainwright. Nothing is read from anywhere else, so one project's settings can never leak
    into another's.
    """

    # The folder in the project root that holds the JSON files.
    _CONFIG_DIR = Path("config")

    @staticmethod
    def load_env_file() -> None:
        """Put the variables from ``.env`` into the environment, if the file exists.

        A variable that is already set wins over the file, so CI and the shell can override a
        developer's local ``.env``. It is safe to call more than once.
        """
        load_dotenv(Path.cwd() / ".env", override=False)

    @classmethod
    def read_json(cls, name: str) -> dict[str, Any]:
        """The contents of ``config/<name>.json``, or an empty dict when there is no such file."""
        path = Path.cwd() / cls._CONFIG_DIR / f"{name}.json"
        if not path.is_file():
            return {}
        return json.loads(path.read_text("utf-8"))

    @classmethod
    def describe_json(cls, name: str) -> str:
        """The path of ``config/<name>.json`` as it should appear in a message."""
        return (cls._CONFIG_DIR / f"{name}.json").as_posix()
