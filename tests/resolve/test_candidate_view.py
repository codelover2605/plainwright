import yaml

from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.choose import CandidateView, YamlViewRenderer
from plainwright.engine.resolve.find import CandidateFinder
from snapshot_helpers import load_tree


def build(page: str, target: str, *scopes: str, source: str = ""):
    """Search a fixture page and build the view, returning the instruction too."""
    instruction = Instruction(
        action="click",
        target=Element(target),
        scopes=tuple(Element(s) for s in scopes),
        source=source,
    )
    result = CandidateFinder(load_tree(page)).find_candidates(instruction)
    return instruction, result, CandidateView(result.groups)


def render_parsed(page: str, target: str, *scopes: str, source: str = "") -> dict:
    """Render the view, then read it back with a real YAML parser."""
    instruction, _, view = build(page, target, *scopes, source=source)
    return yaml.safe_load(YamlViewRenderer().render(instruction, view))


def rendered_candidates(page: str, target: str, *scopes: str) -> list[dict]:
    """Render the view and return every candidate, across groups, as a dict."""
    parsed = render_parsed(page, target, *scopes)
    return [item for group in parsed["candidates"] for item in group["items"]]


def test_ids_run_across_groups_in_page_order() -> None:
    """Candidates are numbered c1, c2, ... over every group."""
    _, result, view = build("applicants", "First Name", "Individual 1")
    assert [view.id_of(candidate) for candidate in view.candidates] == ["c1", "c2"]
    assert view.candidates == result.candidates
    assert len(view.groups) == 2


def test_the_view_reuses_the_found_objects() -> None:
    """Groups and candidates are CandidateFinder's own, not copies."""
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


def test_rendering_is_valid_yaml_in_three_parts() -> None:
    """The sentence, the parsed task, and the candidates, each readable by a YAML parser."""
    parsed = render_parsed(
        "login_register", "Save", "Login", source='click the Save button within "Login"'
    )
    assert parsed["instruction"] == 'click the Save button within "Login"'
    assert parsed["task"] == {
        "action": "click",
        "target": {"text": "Save"},
        "scopes": [{"id": "s1", "text": "Login"}],
    }
    (group,) = parsed["candidates"]
    assert group["group"] == "g1"
    assert group["within"] == [{"scope": "s1", "label": "heading"}]
    assert group["items"][0] == {"id": "c1", "role": "button", "name": "Save"}


def test_same_named_regions_are_told_apart_by_what_surrounds_them() -> None:
    """Both "Individual 1" regions carry the heading of the section they sit in."""
    parsed = render_parsed("applicants", "First Name", "Individual 1")
    first, second = parsed["candidates"]
    assert (first["group"], second["group"]) == ("g1", "g2")
    assert first["within"] == [
        {"scope": "s1", "label": "heading", "under": ['heading "Applicant Details"']}
    ]
    assert second["within"] == [
        {"scope": "s1", "label": "heading", "under": ['heading "Guarantor Details"']}
    ]


def test_the_offer_maps_each_group_to_its_candidates() -> None:
    """What a picker's answer is checked against."""
    _, _, view = build("applicants", "First Name", "Individual 1")
    assert view.offer().groups == {"g1": ["c1"], "g2": ["c2"]}


def test_the_target_and_scopes_share_the_element_shape() -> None:
    """Control words and partial survive for the target and for scopes alike."""
    instruction = Instruction(
        action="type",
        target=Element("First Name", control="field"),
        scopes=(Element("Individual 1", control="section", partial=True),),
        value="Ada",
    )
    result = CandidateFinder(load_tree("applicants")).find_candidates(instruction)
    parsed = yaml.safe_load(YamlViewRenderer().render(instruction, CandidateView(result.groups)))
    assert parsed["task"]["target"] == {"text": "First Name", "control": "field"}
    assert parsed["task"]["scopes"] == [
        {"id": "s1", "text": "Individual 1", "control": "section", "partial": True}
    ]
    assert parsed["task"]["value"] == "Ada"


def test_each_group_points_back_to_its_scopes_by_id() -> None:
    """With two scopes written in either order, a group names both ids, innermost first."""
    parsed = render_parsed("applicants", "First Name", "Applicant Details", "Individual 1")
    ids = {scope["text"]: scope["id"] for scope in parsed["task"]["scopes"]}
    assert ids == {"Applicant Details": "s1", "Individual 1": "s2"}
    for group in parsed["candidates"]:
        assert [entry["scope"] for entry in group["within"]] == ["s2", "s1"]
        assert "under" not in group["within"][1]  # nothing labelled sits above Applicant Details


def test_awkward_labels_cannot_break_the_structure() -> None:
    """Colons, quotes and YAML keywords in what the page wrote stay inside their quotes."""
    instruction = Instruction(
        action="click", target=Element('Yes: "please"'), source='click Yes: "please"'
    )
    view = CandidateView([])
    parsed = yaml.safe_load(YamlViewRenderer().render(instruction, view))
    assert parsed["instruction"] == 'click Yes: "please"'
    assert parsed["task"]["target"] == {"text": 'Yes: "please"'}
