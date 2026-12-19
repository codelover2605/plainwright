import json

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose import CandidateView, JsonViewRenderer
from plainwright.engine.resolve.find import Narrower
from snapshot_helpers import load_tree


def build(page: str, target: str, *scopes: str):
    """Narrow a fixture page and build the view, returning the instruction too."""
    instruction = Instruction(
        action="click",
        target=Element(target),
        scopes=tuple(Element(s) for s in scopes),
    )
    result = Narrower(load_tree(page)).find_candidates(instruction)
    return instruction, result, CandidateView(result.groups)


def rendered_candidates(page: str, target: str, *scopes: str) -> list[dict]:
    """Render the view and return each candidate line as a dict."""
    instruction, _, view = build(page, target, *scopes)
    lines = JsonViewRenderer().render(instruction, view).splitlines()
    return [json.loads(line) for line in lines if line.startswith("  ")]


def test_ids_run_across_groups_in_page_order() -> None:
    """Candidates are numbered c1, c2, ... over every group."""
    _, result, view = build("applicants", "First Name", "Individual 1")
    assert view.ids == ["c1", "c2"]
    assert view.candidates == result.candidates
    assert len(view.groups) == 2


def test_the_view_reuses_the_narrowers_objects() -> None:
    """Groups and candidates are the narrower's own, not copies."""
    _, result, view = build("applicants", "First Name", "Individual 1")
    assert view.groups[0] is result.groups[0]
    assert view.find("c1") is result.candidates[0]


def test_find_id_of_and_group_of() -> None:
    """An id leads to its candidate and group, and back; an unknown id gives None."""
    _, result, view = build("login_register", "Save", "Login")
    second = view.find("c2")
    assert second is not None
    assert view.id_of(second) == "c2"
    assert view.group_of(second) is result.groups[0]
    assert view.find("c99") is None


def test_text_is_shown_only_when_there_is_no_name() -> None:
    """A named button shows its name; a role-less clickable div shows its text instead."""
    by_role = {c["role"]: c for c in rendered_candidates("login_register", "Save", "Login")}
    assert by_role["button"]["name"] == "Save"
    assert "text" not in by_role["button"]
    assert "name" not in by_role["generic"]
    assert by_role["generic"]["text"] == "Save"
    assert by_role["generic"]["clickable"] is True


def test_states_keep_only_what_is_on() -> None:
    """Flags such as disabled are kept for the model."""
    (entry,) = rendered_candidates("kitchen_sink", "Save draft")
    assert entry["states"] == {"disabled": True}


def test_surroundings_name_the_nearest_named_elements() -> None:
    """With no scope, a candidate is described by the named elements around it."""
    _, result, view = build("kitchen_sink", "Save")
    assert view.surroundings(result.candidates[0]) == ['dialog "Edit applicant"']


def test_surroundings_stop_at_the_scope() -> None:
    """The scope already says where the candidate is, so it is not repeated."""
    _, result, view = build("kitchen_sink", "Save", "Edit applicant")
    assert view.surroundings(result.candidates[0]) == []


def test_describe_names_the_scopes() -> None:
    """The error-message line says what the element is and which scope it sits in."""
    _, result, view = build("login_register", "Save", "Register")
    assert view.describe(result.candidates[0]) == 'button "Save" in Register'


def test_json_rendering_is_compact_and_drops_empty_fields() -> None:
    """One JSON object per line, with no nulls, falses or empty lists."""
    instruction, _, view = build("login_register", "Save", "Login")
    lines = JsonViewRenderer().render(instruction, view).splitlines()
    assert json.loads(lines[0]) == {
        "task": {"action": "click", "target": "Save", "scopes": ["Login"]}
    }
    assert json.loads(lines[1]) == {"in": [{"label": "Login", "kind": "heading"}]}
    assert json.loads(lines[2]) == {"id": "c1", "role": "button", "name": "Save"}
    assert lines[2].startswith("  ")
    assert '": ' not in lines[2]  # no padding after colons
