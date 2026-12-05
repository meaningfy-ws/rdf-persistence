"""S3 (packages half): one owner of package paths and exclusion (DEC-2, PD-5)."""

import pytest

from rdf_persistence_generation.uml.models.packages import (
    chain,
    is_converted,
    is_excluded,
    is_within,
    leaf_of,
)

pytestmark = pytest.mark.spec(none="design decision S3|S4|S5")


@pytest.mark.spec(none="design decision S2")
@pytest.mark.parametrize(
    ("path", "expected"),
    [("a/b/c", "c"), ("c", "c"), ("", "")],
)
def test_leaf_of(path: str, expected: str) -> None:
    assert leaf_of(path) == expected, f"leaf_of({path!r})"


@pytest.mark.parametrize(
    ("path", "base", "expected"),
    [
        ("app/library", "app/library", True),
        ("app/library/rare", "library", True),
        ("app/library/rare", "rare", True),
        ("app/library2", "library", False),
        ("app/library", "lib", False),
    ],
)
def test_is_within(path: str, base: str, expected: bool) -> None:
    assert is_within(path, base) is expected, f"is_within({path!r}, {base!r})"


@pytest.mark.parametrize(
    ("package_id", "expected"),
    [
        (3, ("app", "library", "rare")),
        (1, ("app",)),
        (9, ()),
        (4, ("x", "y")),  # a parent loop ends, it does not spin
    ],
)
def test_chain(package_id: int, expected: tuple[str, ...]) -> None:
    names = {1: "app", 2: "library", 3: "rare", 4: "y", 5: "x"}
    parents = {1: None, 2: 1, 3: 2, 4: 5, 5: 4}
    assert chain(package_id, parents, names) == expected, f"chain({package_id})"


@pytest.mark.parametrize(
    ("full", "below", "excluded", "expected"),
    [
        (("app", "old"), ("old",), ["old"], True),
        (("app", "old"), ("old",), ["new"], False),
        (("app",), (), ["app"], True),  # an empty text is skipped; the full one matches
        (("app",), (), ["old"], False),
    ],
)
def test_is_excluded(
    full: tuple[str, ...], below: tuple[str, ...], excluded: list[str], expected: bool
) -> None:
    assert is_excluded(full, below, excluded) is expected, f"is_excluded({full}, {excluded})"


@pytest.mark.parametrize(
    ("path", "excluded", "expected"),
    [
        ("app/library", (), True),
        ("app", (), True),
        ("other/library", (), False),
        ("application", (), False),
        ("app/library/old", ("old",), False),
        ("app/library", ("old",), True),
    ],
)
def test_is_converted(path: str, excluded: tuple[str, ...], expected: bool) -> None:
    assert is_converted(path, "app", excluded) is expected, f"is_converted({path!r}, {excluded})"
