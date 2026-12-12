import plainwright


def test_version() -> None:
    """The package imports and reports a version."""
    assert plainwright.__version__ == "0.1.0"
