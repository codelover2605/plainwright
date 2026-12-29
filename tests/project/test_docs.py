"""The links between the README and the docs lead somewhere."""

import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGES = sorted(
    [
        *ROOT.glob("*.md"),
        *ROOT.glob("docs/*.md"),
        *ROOT.glob("examples/*.md"),
        *ROOT.glob("tests/*.md"),
    ]
)


def without_code(page: Path) -> str:
    """The page without its code blocks, where a "#" is a comment and not a heading."""
    return re.sub(
        r"^```.*?^```", "", page.read_text(encoding="utf-8"), flags=re.MULTILINE | re.DOTALL
    )


def anchors(page: Path) -> set[str]:
    """What GitHub calls each heading in a link."""
    headings = re.findall(r"^#+ (.+)$", without_code(page), re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.relative_to(ROOT).as_posix())
def test_every_link_leads_somewhere(page: Path) -> None:
    """The file is there, and so is the heading."""
    broken = []
    for link in re.findall(r"\]\(([^)\s]+)\)", without_code(page)):
        if re.match(r"\w+:", link):
            continue  # a web address
        path, _, anchor = link.partition("#")
        target = (page.parent / path).resolve() if path else page
        if not target.exists() or (anchor and anchor not in anchors(target)):
            broken.append(link)
    assert broken == []


def test_every_guide_is_linked_from_the_readme() -> None:
    """A guide that nothing links to is not found."""
    readme = without_code(ROOT / "README.md")
    missing = [page.name for page in ROOT.glob("docs/*.md") if f"(docs/{page.name}" not in readme]
    assert missing == []


def test_every_variable_is_in_the_settings_page() -> None:
    """A setting that is not written down is not found."""
    source = "".join(path.read_text(encoding="utf-8") for path in ROOT.glob("src/**/*.py"))
    used = set(re.findall(r"[\"`]((?:LLM|PLAINWRIGHT)_[A-Z_]+)[\"`]", source))
    page = (ROOT / "docs" / "12-settings.md").read_text(encoding="utf-8")
    assert used
    assert [name for name in sorted(used) if f"`{name}`" not in page] == []


def test_every_error_is_in_the_troubleshooting_page() -> None:
    """An author can look up whatever a step raises."""
    source = (ROOT / "src" / "plainwright" / "errors.py").read_text(encoding="utf-8")
    names = re.findall(r"^class (\w+)\((?!Exception|UserWarning)", source, re.MULTILINE)
    page = (ROOT / "docs" / "11-troubleshooting.md").read_text(encoding="utf-8")
    assert names
    assert [name for name in names if f"`{name}`" not in page] == []


def test_the_guides_are_listed_in_order() -> None:
    """The numbers in the file names and in the reading list agree."""
    page = without_code(ROOT / "docs" / "README.md")
    listed = re.findall(r"^(\d+)\. \[.*?\]\((\d\d)(-[^)]+)\)", page, re.MULTILINE)
    assert [int(number) for number, _, _ in listed] == [int(name) for _, name, _ in listed]
    guides = sorted(path.name for path in ROOT.glob("docs/[0-9]*.md"))
    assert [number + rest for _, number, rest in listed] == guides


def test_every_sentence_in_the_guides_is_tested() -> None:
    """The live tests ask a real model to read them, so no guide teaches one that is misread."""
    tested = runpy.run_path(str(ROOT / "tests" / "live" / "reading" / "guide_sentences.py"))
    known = {item[0] for group in ("ACT", "CONDITION", "EXTRACT") for item in tested[group]}
    shown = set()
    for name in ("02-good-tests", "03-act", "04-expect", "05-wait", "06-extract"):
        page = (ROOT / "docs" / f"{name}.md").read_text(encoding="utf-8")
        shown.update(re.findall(r"\bui\.(?:act|expect|wait|extract)\(\s*\"([^\"]+)\"", page))
        rows = re.findall(r"^\|.*\|$", page, re.MULTILINE)
        quoted = {text for row in rows for text in re.findall(r"`([^`]+)`", row)}
        shown.update(text for text in quoted if " " in text)
    assert shown
    assert sorted(shown - known) == []
