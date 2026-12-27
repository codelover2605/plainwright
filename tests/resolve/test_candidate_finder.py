import pytest

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.find import CandidateFinder, FoundCandidates
from plainwright.engine.resolve.snapshot import SnapshotParser
from snapshot_helpers import load_tree


def find_candidates(
    page: str, target: str, *scopes: str, action: str = "click", **term_kwargs
) -> FoundCandidates:
    """Search a fixture page for a target and optional scopes (inner scope first)."""
    instruction = Instruction(
        action=action,
        target=Element(target, **term_kwargs),
        scopes=tuple(Element(s) for s in scopes),
    )
    return CandidateFinder(load_tree(page)).find_candidates(instruction)


def roles(result: FoundCandidates) -> list[str]:
    """The role of each candidate, in result order."""
    return [c.node.role for c in result.candidates]


# --- no scope -------------------------------------------------------------------------------


def test_without_scope_every_match_is_kept_in_one_group() -> None:
    """With no scope, all matches share one unscoped group."""
    result = find_candidates("login_register", "Save")
    assert len(result.candidates) == 3
    assert len(result.groups) == 1
    assert result.groups[0].scopes == ()


def test_clickable_generic_is_a_candidate_through_cursor_pointer() -> None:
    """A role-less element is a target when it shows a pointer cursor."""
    result = find_candidates("kitchen_sink", "Legacy Save")
    (candidate,) = result.candidates
    assert candidate.node.role == "generic"
    assert candidate.node.is_clickable


def test_labels_that_are_not_operable_are_not_candidates() -> None:
    # "First Name" is both a textbox name and a text label; only the textbox can be targeted.
    """Plain label text next to a field is not a target; the field is."""
    result = find_candidates("kitchen_sink", "First Name")
    assert roles(result) == ["textbox"]


def test_no_match_reports_a_miss() -> None:
    """A term found nowhere gives no candidates and says so in the trace."""
    result = find_candidates("kitchen_sink", "Does not exist")
    assert result.candidates == []
    assert "miss" in result.trace_text()


def test_iframe_content_is_reachable() -> None:
    """Elements inside an iframe are found, with their frame ref."""
    (candidate,) = find_candidates("kitchen_sink", "Inside frame").candidates
    assert candidate.node.ref == "f1e2"


# --- scopes ---------------------------------------------------------------------------------


def test_heading_scope_picks_the_right_section() -> None:
    """A heading scope keeps only the matches inside that section."""
    login = find_candidates("login_register", "Save", "Login")
    assert len(login.groups) == 1
    assert len(login.candidates) == 2  # the button and the clickable div, both in Login
    register = find_candidates("login_register", "Save", "Register")
    assert roles(register) == ["button"]


def test_login_text_and_level_one_heading_are_not_scope_markers() -> None:
    """Prose, links and the level-1 heading do not count as the Login scope.

    The page has an h1 "Login", prose mentioning Login and a "Login help" link.
    """
    result = find_candidates("login_register", "Username", "Login")
    (entry,) = result.groups[0].scopes
    assert entry.label_kind == "heading"
    assert entry.label_node.level == 2
    assert "scope-skip" in result.trace_text()


def test_scope_that_matches_nothing_yields_no_candidates() -> None:
    """An unknown scope drops every candidate instead of being skipped."""
    result = find_candidates("login_register", "Save", "Billing")
    assert result.candidates == []
    assert "0 region marker" in result.trace_text()


def test_any_named_aria_role_can_scope_its_contents() -> None:
    """No container list: a group, a list or any other named role scopes its own subtree."""
    tree = SnapshotParser().parse(
        '- group "Billing" [ref=e1]:\n  - button "Save" [ref=e2]\n'
        '- list "Actions" [ref=e3]:\n  - button "Save" [ref=e4]'
    )
    for scope, expected_ref in (("Billing", "e2"), ("Actions", "e4")):
        result = CandidateFinder(tree).find_candidates(
            Instruction(action="click", target=Element("Save"), scopes=(Element(scope),))
        )
        assert [c.node.ref for c in result.candidates] == [expected_ref]
        assert result.groups[0].scopes[0].label_kind == "self"


def test_text_without_an_accessible_name_is_not_a_scope() -> None:
    """A node with no accessible name labels no region, even if its text matches."""
    tree = SnapshotParser().parse('- paragraph [ref=e1]: Billing\n- button "Save" [ref=e2]')
    result = CandidateFinder(tree).find_candidates(
        Instruction(action="click", target=Element("Save"), scopes=(Element("Billing"),))
    )
    assert result.candidates == []
    assert "scope-skip" in result.trace_text()


def test_named_container_is_a_scope() -> None:
    """A named dialog scopes its contents."""
    result = find_candidates("kitchen_sink", "Save", "Edit applicant")
    (candidate,) = result.candidates
    assert candidate.node.name == "Save"
    assert result.groups[0].scopes[0].label_kind == "self"
    assert result.groups[0].scopes[0].region_node.role == "dialog"


def test_nested_scopes_resolve_inner_to_outer() -> None:
    """Each scope's region must enclose the previous one."""
    result = find_candidates("applicants", "First Name", "Individual 1", "Applicant Details")
    (region,) = result.groups
    assert [e.wording for e in region.scopes] == ["Individual 1", "Applicant Details"]
    assert region.scopes[0].region_node.is_ancestor_of(region.candidates[0].node)
    assert region.scopes[1].region_node.is_ancestor_of(region.scopes[0].region_node)
    assert len(result.candidates) == 1


def test_same_heading_text_in_two_sections_needs_the_outer_scope() -> None:
    """A repeated inner heading is told apart by the outer scope."""
    assert len(find_candidates("applicants", "First Name", "Individual 1").groups) == 2
    both = find_candidates("applicants", "First Name", "Individual 1", "Guarantor Details")
    assert len(both.candidates) == 1


def test_scopes_that_do_not_nest_drop_the_candidate() -> None:
    # Individual 2 exists only under Applicant Details.
    """Scopes that do not enclose each other drop the candidate."""
    result = find_candidates("applicants", "First Name", "Individual 2", "Guarantor Details")
    assert result.candidates == []
    assert "dropped" in result.trace_text()


def test_scopes_can_be_written_in_any_order() -> None:
    """Outer-first and inner-first give the same element, arranged by the page's nesting."""
    inner_first = find_candidates("applicants", "First Name", "Individual 2", "Applicant Details")
    outer_first = find_candidates("applicants", "First Name", "Applicant Details", "Individual 2")
    assert len(outer_first.candidates) == 1
    assert outer_first.candidates[0].node.ref == inner_first.candidates[0].node.ref
    for result in (inner_first, outer_first):
        (group,) = result.groups
        assert [e.wording for e in group.scopes] == ["Individual 2", "Applicant Details"]
        assert [e.position for e in group.scopes] == [1, 2]


def test_two_scopes_never_share_one_region() -> None:
    """Naming the same region twice cannot be satisfied by a single region."""
    result = find_candidates("applicants", "First Name", "Individual 2", "Individual 2")
    assert result.candidates == []


def test_scope_digits_are_never_fuzzy() -> None:
    """A scope with a different number matches nothing."""
    assert find_candidates("applicants", "First Name", "Individual 3").candidates == []


def test_partial_scope_matches_a_changing_heading() -> None:
    """A partial scope matches a heading by a stable fragment."""
    tree_result = CandidateFinder(load_tree("applicants")).find_candidates(
        Instruction(
            action="type",
            target=Element("First Name"),
            scopes=(Element("Individual 2"), Element("Applicant", partial=True)),
        )
    )
    assert len(tree_result.candidates) == 1


# --- control words and ordering -------------------------------------------------------------


@pytest.mark.parametrize(
    ("control", "refs"),
    [
        (None, ["e1", "e2", "e3"]),
        ("dropdown", ["e1", "e2", "e3"]),
        ("button", ["e2"]),
        ("link", ["e1"]),
        ("tab", ["e1", "e2", "e3"]),
    ],
)
def test_a_kind_word_prefers_the_real_thing(control: str | None, refs: list[str]) -> None:
    """A link, a button and a clickable div are all named "Go".

    With no real tab among them, all that could be drawn as one are kept. "dropdown" cannot be
    checked, so it is left to the stage that chooses.
    """
    text = '- link "Go" [ref=e1]\n- button "Go" [ref=e2]\n- generic [ref=e3] [cursor=pointer]: Go'
    result = CandidateFinder(SnapshotParser().parse(text)).find_candidates(
        Instruction(action="click", target=Element("Go", control=control))
    )
    assert [candidate.node.ref for candidate in result.candidates] == refs


@pytest.mark.parametrize(
    ("action", "refs"), [("select", ["e2"]), ("type", ["e2"]), ("click", ["e1", "e2"])]
)
def test_text_loses_to_a_control_that_can_be_changed(action: str, refs: list[str]) -> None:
    """A column title called "Country" is not where an option is chosen."""
    text = '- generic "Country" [ref=e1]\n- combobox "Country" [ref=e2]'
    result = CandidateFinder(SnapshotParser().parse(text)).find_candidates(
        Instruction(action=action, target=Element("Country"))
    )
    assert [candidate.node.ref for candidate in result.candidates] == refs


def test_aria_roles_come_from_playwright() -> None:
    """The role list is read from Playwright, not hand-written."""
    from plainwright.engine.resolve.find.scope_markers import ARIA_ROLES

    assert {"button", "link", "combobox", "menuitem"} <= ARIA_ROLES
    assert "dropdown" not in ARIA_ROLES  # not an ARIA role, so it can only ever be ignored


def test_any_named_role_can_be_a_target() -> None:
    """A cell is a target like a button. A heading is one only when the author says heading."""
    assert roles(find_candidates("kitchen_sink", "Notes", control="heading")) == ["heading"]
    assert roles(find_candidates("kitchen_sink", "Notes")) == []
    assert roles(find_candidates("kitchen_sink", "Live")) == ["cell"]


def test_options_without_a_ref_are_not_targets() -> None:
    # Playwright gives <option> no ref, so a radio "Mr" is the only addressable "Mr".
    """Options have no ref in the snapshot, so they cannot be targets."""
    assert roles(find_candidates("kitchen_sink", "Mr")) == ["radio"]


def test_a_wrapper_around_a_matching_node_is_not_a_second_candidate() -> None:
    """An outer node that only wraps a match is dropped for the inner one."""
    tree = SnapshotParser().parse(
        '- generic [ref=e1] [cursor=pointer]:\n  - link "Go" [ref=e2] [cursor=pointer]'
    )
    result = CandidateFinder(tree).find_candidates(
        Instruction(action="click", target=Element("Go"))
    )
    assert [c.node.ref for c in result.candidates] == ["e2"]
