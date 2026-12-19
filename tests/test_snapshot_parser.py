import pytest

from plainwright.engine.resolve.snapshot import SnapshotParser
from plainwright.errors import SnapshotParseError
from snapshot_helpers import find, find_all, load_tree


def test_kitchen_sink_structure() -> None:
    """The tree has the right top-level shape, heading level and ref."""
    tree = load_tree("kitchen_sink")
    top = tree.root.children[0]
    assert top.role == "generic"
    assert top.states == {"active": True}
    assert [c.role for c in top.children] == ["heading", "navigation", "main"]

    heading = find(tree, "heading", "Account")
    assert heading.level == 1
    assert heading.ref == "e2"


def test_property_lines_attach_to_their_node() -> None:
    """/url and /placeholder lines become props of the node above."""
    tree = load_tree("kitchen_sink")
    assert find(tree, "link", "Home").props == {"url": "/home"}
    assert find(tree, "textbox", "First Name").props == {"placeholder": "e.g. Ann"}


def test_value_text_child_and_inline_text() -> None:
    """Field values appear as text children and inline text."""
    tree = load_tree("kitchen_sink")
    textbox = find(tree, "textbox", "First Name")
    assert [c.text for c in textbox.children] == ["Ann"]
    assert find(tree, "textbox", "Comment").text == "hello world"


def test_flags_become_states_and_attributes() -> None:
    """Flags become states, and a pointer cursor becomes is_clickable."""
    tree = load_tree("kitchen_sink")
    assert find(tree, "checkbox", "Subscribed").states["checked"] is True
    assert find(tree, "button", "Save draft").states["disabled"] is True
    assert find(tree, "option", "Mrs").states["selected"] is True
    legacy = find(tree, "generic", "Legacy Save")
    assert legacy.text == "Legacy Save"
    assert legacy.is_clickable
    assert find(tree, "radio", "Mr").states["checked"] is True


def test_unnamed_node_and_label() -> None:
    """A node with no name has no label but still has a ref."""
    tree = load_tree("kitchen_sink")
    unnamed = [b for b in find_all(tree, "button") if b.name is None]
    assert len(unnamed) == 1
    assert unnamed[0].label is None
    assert unnamed[0].has_ref


def test_quoted_inline_text_is_decoded() -> None:
    """Quotes inside inline text come back unescaped."""
    tree = load_tree("kitchen_sink")
    paragraph = find(tree, "paragraph")
    assert paragraph.text == 'Total: 5 items. Say "hi" to the team.'


def test_iframe_children_keep_frame_refs() -> None:
    """Nodes inside an iframe keep their frame-prefixed refs."""
    tree = load_tree("kitchen_sink")
    inside = find(tree, "button", "Inside frame")
    assert inside.ref == "f1e2"
    assert inside.parent is not None
    assert inside.parent.role == "iframe"


def test_ancestors_and_document_order() -> None:
    """Ancestors run up to the root and nodes are numbered in page order."""
    tree = load_tree("applicants")
    textbox = find_all(tree, "textbox", "First Name")[0]
    roles = [a.role for a in textbox.ancestors()]
    assert roles[0] == "generic"
    assert roles[-1] == "root"
    assert [n.index for n in tree.nodes] == list(range(len(tree.nodes)))
    assert tree.by_ref(textbox.ref or "") is textbox


@pytest.mark.parametrize(
    ("line", "expected_name", "expected_ref"),
    [
        ('- button "Say \\"hi\\"" [ref=e1]', 'Say "hi"', "e1"),
        ('- checkbox "Opt in" [checked] [ref=e2]', "Opt in", "e2"),
        ('- link "Home" [ref=e3] [cursor=pointer]:', "Home", "e3"),
        ("- button [ref=e4]", None, "e4"),
    ],
)
def test_line_shapes(line: str, expected_name: str | None, expected_ref: str) -> None:
    """Each line shape yields the expected name and ref."""
    (node,) = SnapshotParser().parse(line).nodes
    assert node.name == expected_name
    assert node.ref == expected_ref


def test_single_quoted_and_plain_scalars() -> None:
    """Single-quoted and plain inline text are read correctly."""
    tree = SnapshotParser().parse("- generic:\n  - text: 'it''s'\n  - text: plain words")
    assert [n.text for n in tree.nodes if n.role == "text"] == ["it's", "plain words"]


def test_blank_lines_are_ignored() -> None:
    """Blank lines do not create nodes."""
    assert len(SnapshotParser().parse('\n- main:\n\n  - button "A"\n').nodes) == 2


def test_unknown_shape_fails_loudly_with_line_number() -> None:
    """Unexpected text on a line raises with that line's number."""
    with pytest.raises(SnapshotParseError) as excinfo:
        SnapshotParser().parse('- main:\n  - button "A" junk')
    assert excinfo.value.line_no == 2


def test_invalid_yaml_fails_loudly_with_line_number() -> None:
    """Text that is not valid YAML raises with a line number."""
    with pytest.raises(SnapshotParseError) as excinfo:
        SnapshotParser().parse('- main:\n  - "unterminated')
    assert excinfo.value.line_no >= 2


def test_values_stay_text() -> None:
    """true, 5 and null stay as written, never converted."""
    tree = SnapshotParser().parse("- generic:\n  - text: true\n  - text: 5\n  - text: null")
    assert [n.text for n in tree.nodes if n.role == "text"] == ["true", "5", "null"]


def test_name_with_yaml_special_characters() -> None:
    """Names containing #, colons and commas are read intact."""
    tree = SnapshotParser().parse("- 'button \"Item #5: a, b\" [ref=e1]'")
    assert tree.nodes[0].name == "Item #5: a, b"


def test_empty_snapshot_has_no_nodes() -> None:
    """An empty snapshot gives an empty tree."""
    assert SnapshotParser().parse("").nodes == []


def test_every_fixture_parses() -> None:
    """Every saved fixture snapshot parses without error."""
    for name in ("kitchen_sink", "login_register", "applicants"):
        assert load_tree(name).nodes
