import pytest

from plainwright.engine.resolve.choose import Offer


@pytest.fixture
def offer() -> Offer:
    """Two groups: g1 holds c1 and c2, g2 holds c3."""
    return Offer({"g1": ["c1", "c2"], "g2": ["c3"]})


def test_a_candidate_in_its_group_is_fine(offer: Offer) -> None:
    """The one valid shape of an answer."""
    assert offer.problem_with("g1", "c2") is None
    assert offer.problem_with("g2", "c3") is None


def test_a_missing_group_is_a_problem(offer: Offer) -> None:
    """A candidate alone is not an answer: the group is part of it."""
    problem = offer.problem_with(None, "c1")
    assert problem is not None
    assert "group" in problem
    assert "g1, g2" in problem


def test_an_unknown_group_is_a_problem(offer: Offer) -> None:
    """A group that was never shown is rejected, and the real ones are listed."""
    problem = offer.problem_with("g9", "c1")
    assert problem is not None
    assert "'g9' is not a group" in problem


def test_a_candidate_in_another_group_is_a_problem(offer: Offer) -> None:
    """The pair must agree: c3 is in g2, so g1 with c3 is wrong, and the message says what g1 has."""
    problem = offer.problem_with("g1", "c3")
    assert problem is not None
    assert "'c3' is not in group g1" in problem
    assert "c1, c2" in problem


def test_an_unknown_candidate_is_a_problem(offer: Offer) -> None:
    """An invented id is rejected the same way."""
    assert offer.problem_with("g1", "c9") is not None
