"""Read Playwright's AI-mode aria snapshot text into a tree."""

from __future__ import annotations

import json

import yaml

from plainwright.engine.resolve.snapshot.node import Node
from plainwright.engine.resolve.snapshot.snapshot_tree import SnapshotTree
from plainwright.errors import SnapshotParseError

# PyYAML's C parser when libyaml is available (much faster), else the pure-Python one.
# The Base loaders keep every value as text, so "true", "5" and "null" stay as written.
_YamlLoader = getattr(yaml, "CBaseLoader", yaml.BaseLoader)


class SnapshotParser:
    """Turns snapshot text into a SnapshotTree.

    Playwright prints the snapshot as YAML, so PyYAML handles the structure: indentation,
    quoting and inline text. What PyYAML cannot read is Playwright's own notation inside each
    line, ``role "name" [flag] [ref=e1]``, so that part is read here with a small scanner.

    A line the parser cannot read raises SnapshotParseError, so a format change in a newer
    Playwright shows up as an error and never as a silently wrong tree.
    """

    def parse(self, text: str) -> SnapshotTree:
        """Turn the whole snapshot text into a tree. This is the only public method.

        Steps:
          1. Let PyYAML read the text into a YAML tree. It understands indentation, quotes and
             inline text, and it records the line number of every item.
          2. Walk that YAML tree and build one Node per item, attached under its parent.

        Example input::

            - main [ref=e9]:
              - button "Save" [ref=e12]

        gives a root with one child, ``main``, which has one child, the ``button`` named "Save".

        An empty snapshot gives a tree with no nodes. Raises SnapshotParseError, with the line
        number and the offending line, when the text is not valid YAML or is not shaped like
        a snapshot.
        """
        lines = text.splitlines()
        try:
            document = yaml.compose(text, Loader=_YamlLoader)
        except yaml.YAMLError as error:
            mark = getattr(error, "problem_mark", None)
            line_no = mark.line + 1 if mark is not None else 1
            reason = getattr(error, "problem", None) or "not valid YAML"
            raise self._error(lines, line_no, reason) from error

        root = Node(role="root")
        nodes: list[Node] = []
        if document is None:  # empty snapshot
            return SnapshotTree(root=root, nodes=nodes)
        if not isinstance(document, yaml.SequenceNode):
            raise self._error(lines, document.start_mark.line + 1, "expected a list of nodes")
        self._read_children(document, root, nodes, lines)
        return SnapshotTree(root=root, nodes=nodes)

    def _read_children(
        self, sequence: yaml.SequenceNode, parent: Node, nodes: list[Node], lines: list[str]
    ) -> None:
        """Read every item of a YAML list and attach each one under ``parent``.

        A snapshot is a list of lines, and a line with children holds another list. This method
        handles one such list and calls ``_read_item`` for each entry. Reading a line that has
        children calls this method again for them, so nesting of any depth works.

        ``nodes`` is the flat list of every node found so far. It is shared by all the calls so
        that each node gets its place in document order.
        """
        for item in sequence.value:
            self._read_item(item, parent, nodes, lines)

    def _read_item(
        self, item: yaml.Node, parent: Node, nodes: list[Node], lines: list[str]
    ) -> None:
        """Read one entry of the list. There are three shapes, and each is handled differently.

        1. A bare line, which is a node with no children and no inline text::

               - button "Save" [ref=e1]

        2. A property of the parent, whose key starts with ``/``. It is stored on the parent
           in ``props`` and does not become a node::

               - /url: /home

        3. A ``key: value`` pair. The key is the node's header. The value is either inline
           text (``- text: Hello``) or a nested list of children::

               - link "Home" [ref=e6]:
                 - /url: /home

        Anything else, such as two keys on one line, raises SnapshotParseError.
        """
        line_no = item.start_mark.line + 1

        # A leaf: `- button "Save" [ref=e1]`.
        if isinstance(item, yaml.ScalarNode):
            self._attach(self._read_header(item.value, line_no, lines), parent, nodes)
            return

        if not isinstance(item, yaml.MappingNode) or len(item.value) != 1:
            raise self._error(lines, line_no, "expected a single `key: value` line")
        key, value = item.value[0]
        if not isinstance(key, yaml.ScalarNode):
            raise self._error(lines, line_no, "expected a text key")

        # A property of the parent: `- /url: /home`.
        if key.value.startswith("/"):
            if not isinstance(value, yaml.ScalarNode):
                raise self._error(lines, line_no, "expected a text value")
            parent.props[key.value[1:]] = value.value
            return

        # A node with children or inline text: `- link "Home" [ref=e6]:` or `- text: Hello`.
        node = self._read_header(key.value, line_no, lines)
        self._attach(node, parent, nodes)
        if isinstance(value, yaml.ScalarNode):
            node.text = value.value or None
        elif isinstance(value, yaml.SequenceNode):
            self._read_children(value, node, nodes, lines)
        else:
            raise self._error(lines, line_no, "expected text or a list under this line")

    @staticmethod
    def _attach(node: Node, parent: Node, nodes: list[Node]) -> None:
        """Link a new node into the tree.

        Sets the node's parent, adds it to the parent's children, and gives it an ``index``
        equal to the number of nodes seen so far. Because items are read top to bottom, that
        index is the node's position in the page, and a parent always has a lower index than
        its children.
        """
        node.parent = parent
        node.index = len(nodes)
        parent.children.append(node)
        nodes.append(node)

    def _read_header(self, header: str, line_no: int, lines: list[str]) -> Node:
        """Read the header of a line, ``role "name" [flag] [key=value]``, into a Node.

        PyYAML hands over this text as one plain string, so it is read here, left to right:

          - the role, which runs up to the first space (``button``)
          - an optional name in double quotes, with backslash escapes (``"Save"``)
          - any number of flags in square brackets, with an optional value
            (``[checked]``, ``[ref=e12]``, ``[level=2]``)

        Example: ``button "Save" [disabled] [ref=e12]`` gives role ``button``, name ``Save``,
        the state ``disabled`` and the ref ``e12``.

        Raises SnapshotParseError for a missing role, a quote or bracket that never closes, or
        any other text it does not recognise.
        """
        # The role runs up to the first space.
        end = header.find(" ")
        role = header if end == -1 else header[:end]
        if not role or not role[0].isalpha():
            raise self._error(lines, line_no, "expected a role")
        node = Node(role=role)
        pos = len(role)

        while pos < len(header):
            char = header[pos]
            if char == " ":
                pos += 1
            elif char == '"' and node.name is None:
                # The accessible name: double-quoted, with backslash escapes.
                close = self._find_closing_quote(header, pos)
                if close == -1:
                    raise self._error(lines, line_no, "name has no closing quote")
                node.name = self._unescape(header[pos + 1 : close])
                pos = close + 1
            elif char == "[":
                # A flag: [checked] or [ref=e1].
                close = header.find("]", pos)
                if close == -1:
                    raise self._error(lines, line_no, "flag has no closing bracket")
                flag, has_value, value = header[pos + 1 : close].partition("=")
                self._set_flag(node, flag, value if has_value else None)
                pos = close + 1
            else:
                raise self._error(lines, line_no, f"unexpected text {header[pos:]!r}")
        return node

    @staticmethod
    def _find_closing_quote(text: str, open_at: int) -> int:
        """Find the quote that ends a quoted name.

        ``open_at`` is the position of the opening quote. A backslash escapes the next character,
        so in ``"Say \\"hi\\""`` the quotes after the backslashes do not end the name.

        Returns the position of the closing quote, or -1 if the name never closes.
        """
        pos = open_at + 1
        while pos < len(text):
            if text[pos] == "\\":
                pos += 2  # skip the escaped character
            elif text[pos] == '"':
                return pos
            else:
                pos += 1
        return -1

    @staticmethod
    def _set_flag(node: Node, flag: str, value: str | None) -> None:
        """Store one bracketed flag on the node.

        ``flag`` is the word in the brackets and ``value`` is what follows ``=``, or None.

          - ``ref=e12``        sets ``node.ref``
          - ``cursor=pointer`` sets ``node.is_clickable`` (any other cursor is ignored)
          - ``level=2``        sets ``node.level`` (headings only)
          - anything else      goes into ``node.states``: ``[checked]`` stores True and
                               ``[pressed=mixed]`` stores "mixed"
        """
        if flag == "ref":
            node.ref = value
        elif flag == "cursor":
            node.is_clickable = value == "pointer"
        elif flag == "level" and value is not None and value.isdigit():
            node.level = int(value)
        else:
            node.states[flag] = True if value is None else value

    @staticmethod
    def _unescape(inner: str) -> str:
        """Turn the text between a name's quotes into the real name.

        Names are written like JSON strings, so ``Say \\"hi\\"`` becomes ``Say "hi"`` and
        ``\\u00e9`` becomes ``é``. If the text is not valid JSON-style escaping, only the
        two common escapes (a quote and a backslash) are undone, so an odd name never crashes.
        """
        try:
            return json.loads(f'"{inner}"')
        except json.JSONDecodeError:
            return inner.replace('\\"', '"').replace("\\\\", "\\")

    @staticmethod
    def _error(lines: list[str], line_no: int, reason: str) -> SnapshotParseError:
        """Build a SnapshotParseError that shows the line that caused it.

        ``line_no`` counts from 1. If it is outside the text (for example an error at the very
        end), the quoted line is left empty instead of failing again.
        """
        line = lines[line_no - 1] if 0 < line_no <= len(lines) else ""
        return SnapshotParseError(line_no, line, reason)
