import pytest

from plainwright.engine.resolve.find import TextMatcher, Tier


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  First   Name ", "first name"),
        ("Street *", "street"),
        ("† Notes", "notes"),
        ("ＬＯＧＩＮ", "login"),
        ("Customer\u2019s \u201cusual\u201d name", 'customer\'s "usual" name'),
    ],
)
def test_normalise(raw: str, expected: str) -> None:
    """Case, width, spacing and required-field markers are folded away."""
    assert TextMatcher.without_marker(TextMatcher.normalise(raw)) == expected


def test_exact_ignores_case_markers_and_spacing() -> None:
    """Differences in case, markers and spacing still match exactly."""
    assert TextMatcher("first name").match("First Name *") is Tier.EXACT
    assert TextMatcher("Save").match("  save ") is Tier.EXACT


def test_spacing_ignored_lets_login_find_log_in() -> None:
    """A content term ignores spaces, so 'login' finds 'Log in'."""
    assert TextMatcher("login").match("Log in") is Tier.SPACING_IGNORED


def test_spacing_is_kept_for_scopes() -> None:
    """Scopes never ignore spaces, so camelCase names cannot satisfy them."""
    scope = TextMatcher("identity verification", ignore_spacing=False)
    assert scope.match("identityVerificationDocumentType") is None
    assert TextMatcher("log in", ignore_spacing=False).match("Login") is None


def test_prefix_is_not_a_match() -> None:
    """A label that merely starts with the term does not match."""
    assert TextMatcher("Street").match("Secondary Street") is None
    assert TextMatcher("Save").match("Save draft") is None


def test_digits_must_agree() -> None:
    """Numbers are never fuzzy: 'Guest 2' does not match 'Guest 1'."""
    assert TextMatcher("Guest 2").match("Guest 1") is None
    assert TextMatcher("Guest 1").match("Guest 1") is Tier.EXACT


def test_fragment_matches_whole_words_only_when_asked() -> None:
    """Partial matching needs the flag and whole words."""
    assert TextMatcher("Guest").match("Guest 1 details") is None
    assert TextMatcher("Guest", partial=True).match("Guest 1 details") is Tier.FRAGMENT
    assert TextMatcher("Gue", partial=True).match("Guest 1 details") is None


def test_fragment_still_requires_digits() -> None:
    """Even a partial match needs every number in the term."""
    assert TextMatcher("Guest 2", partial=True).match("Guest 1 details") is None


def test_empty_label_or_term_never_matches() -> None:
    """A missing or empty label, or an empty term, never matches."""
    assert TextMatcher("Save").match(None) is None
    assert TextMatcher("Save").match("") is None
    assert TextMatcher("").match("Save") is None


def test_one_matcher_can_check_many_labels() -> None:
    """A matcher is built once and reused for every label on the page."""
    matcher = TextMatcher("Save")
    assert [matcher.match(label) for label in ("Save", "Cancel", "save")] == [
        Tier.EXACT,
        None,
        Tier.EXACT,
    ]


def test_suggest_similar_fixes_typos_but_not_numbers() -> None:
    """Suggestions fix typos but never offer a different number."""
    labels = ["First Name", "Last Name", "Guest 1", "Guest 2"]
    assert TextMatcher("Frist Name").suggest_similar(labels)[0] == "First Name"
    assert TextMatcher("Guest 3").suggest_similar(labels) == []
    assert TextMatcher("Guest 2").suggest_similar(labels) == ["Guest 2"]


def test_suggest_similar_with_nothing_close_is_empty() -> None:
    """Unrelated text gets no suggestions."""
    assert TextMatcher("zzzzqqq").suggest_similar(["First Name", "Save"]) == []
