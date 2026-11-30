"""S4: a note is a description only when it says something (PD-2, PD-11)."""

import pytest

from rdf_persistence_generation.uml.definitions import has_note


@pytest.mark.parametrize(
    ("note", "expected"),
    [
        pytest.param(None, False, id="none"),
        pytest.param("", False, id="empty"),
        pytest.param(" \r\n ", False, id="whitespace-only"),
        pytest.param("x", True, id="text"),
    ],
)
def test_a_note_counts_only_when_it_has_text(note: str | None, expected: bool) -> None:
    assert has_note(note) is expected, f"has_note({note!r}) should be {expected}"
