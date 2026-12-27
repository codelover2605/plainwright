"""The coding conventions in docs/architecture.md, checked so they cannot drift."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import get_args

from pydantic_ai import models

from plainwright.engine.parser.verbs import ACTS, CONDITIONS, READS, ActVerb, CheckVerb, ReadVerb

SOURCE = Path(__file__).resolve().parents[2] / "src" / "plainwright"
# pytest needs fixtures to be functions, and one with a clean-up to yield.
FIXTURES = "testing/pytest_plugin.py"
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
# Files that hold a table or a family of small classes, and are named after what they hold.
NAMED_AFTER_CONTENTS = {
    "assertion.py",  # Assert: "assert" is a Python keyword
    "config.py",
    "draft.py",
    "errors.py",
    "examples.py",
    "kinds.py",
    "llm.py",
    "parsing_prompt.py",
    "usage.py",
    "verbs.py",
}


def modules() -> list[tuple[str, ast.Module]]:
    """Every source file, parsed, with its path for messages."""
    return [
        (path.relative_to(SOURCE).as_posix(), ast.parse(path.read_text(encoding="utf-8")))
        for path in sorted(SOURCE.rglob("*.py"))
    ]


def classes() -> list[tuple[str, ast.ClassDef]]:
    """Every class in the source, with its file."""
    return [
        (name, node)
        for name, tree in modules()
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
    ]


def is_private(name: str) -> bool:
    """A leading underscore, but not a special method such as __init__."""
    return name.startswith("_") and not name.endswith("__")


def test_there_are_no_module_level_functions() -> None:
    """Behaviour lives in classes."""
    found = [
        f"{name}: {node.name}"
        for name, tree in modules()
        for node in tree.body
        if isinstance(node, FUNCTIONS) and name != FIXTURES
    ]
    assert found == []


def test_a_file_is_named_after_its_class() -> None:
    """Knowing the class is enough to open the file."""
    misnamed = []
    for name, tree in modules():
        path = Path(name)
        public = [
            node.name
            for node in tree.body
            if isinstance(node, ast.ClassDef) and not is_private(node.name)
        ]
        names = [re.sub(r"(?<!^)(?=[A-Z])", "_", cls).lower() for cls in public]
        if public and path.stem not in names and path.name not in NAMED_AFTER_CONTENTS:
            misnamed.append(f"{name}: {public}")
    assert misnamed == []


def test_a_package_lists_its_files() -> None:
    """The docstring of ``__init__.py`` is the map of the folder, so it must be complete."""
    wrong = []
    for init in SOURCE.rglob("__init__.py"):
        if init.parent == SOURCE:
            continue
        guide = ast.get_docstring(ast.parse(init.read_text(encoding="utf-8"))) or ""
        listed = set(re.findall(r"^(\w+(?:\.py|/)) ", guide, re.MULTILINE))
        files = {path.name for path in init.parent.glob("*.py")} - {"__init__.py"}
        folders = {f"{path.parent.name}/" for path in init.parent.glob("*/__init__.py")}
        if listed != files | folders:
            wrong.append(f"{init.parent.name}: {sorted(listed ^ (files | folders))}")
    assert wrong == []


def test_there_are_no_generators() -> None:
    """Plain loops that return lists are easier to follow and to step through."""
    found = [
        f"{name}:{node.lineno}"
        for name, tree in modules()
        for node in ast.walk(tree)
        if isinstance(node, (ast.Yield, ast.YieldFrom)) and name != FIXTURES
    ]
    assert found == []


def test_modules_classes_and_methods_have_docstrings() -> None:
    """Every module says what it is for, and so does every class and method."""
    missing = [name for name, tree in modules() if not ast.get_docstring(tree)]
    for name, cls in classes():
        if not ast.get_docstring(cls):
            missing.append(f"{name}: {cls.name}")
        for item in cls.body:
            if isinstance(item, FUNCTIONS) and not ast.get_docstring(item):
                missing.append(f"{name}: {cls.name}.{item.name}")
    assert missing == []


def test_private_methods_come_last() -> None:
    """A reader meets what a class offers before how it does it."""
    misplaced = []
    for name, cls in classes():
        seen_private = False
        for item in cls.body:
            if not isinstance(item, FUNCTIONS):
                continue
            if is_private(item.name):
                seen_private = True
            elif seen_private:
                misplaced.append(f"{name}: {cls.name}.{item.name}")
    assert misplaced == []


def test_every_class_field_is_explained() -> None:
    """The comment sits right above the field."""
    unexplained = []
    for path in sorted(SOURCE.rglob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for node in ast.walk(ast.parse("\n".join(lines))):
            if not isinstance(node, ast.ClassDef):
                continue
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and not lines[
                    item.lineno - 2
                ].strip().startswith("#"):
                    unexplained.append(f"{path.name}: {node.name}.{ast.unparse(item.target)}")
    assert unexplained == []


def test_offline_tests_cannot_call_a_real_model() -> None:
    """A test that forgets to script its model fails instead of spending money."""
    assert models.ALLOW_MODEL_REQUESTS is False


def test_every_verb_in_the_schema_is_described_once() -> None:
    """The model may answer with exactly the verbs the tables describe."""
    assert set(ACTS) == set(get_args(ActVerb))
    assert set(CONDITIONS) == set(get_args(CheckVerb))
    assert set(READS) == set(get_args(ReadVerb))
