"""The links between the README and the docs lead somewhere."""

import re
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
    page = (ROOT / "docs" / "settings.md").read_text(encoding="utf-8")
    assert used
    assert [name for name in sorted(used) if f"`{name}`" not in page] == []


def test_every_error_is_in_the_troubleshooting_page() -> None:
    """An author can look up whatever a step raises."""
    source = (ROOT / "src" / "plainwright" / "errors.py").read_text(encoding="utf-8")
    names = re.findall(r"^class (\w+)\((?!Exception|UserWarning)", source, re.MULTILINE)
    page = (ROOT / "docs" / "troubleshooting.md").read_text(encoding="utf-8")
    assert names
    assert [name for name in names if f"`{name}`" not in page] == []


def test_every_guide_is_in_the_menu_of_the_site() -> None:
    """The site's own check does not notice a page that is missing from the menu."""
    menu = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    guides = {page.name for page in ROOT.glob("docs/*.md")} - {"architecture.md"}
    assert [name for name in sorted(guides) if f": {name}\n" not in menu] == []
