"""The two domain errors of the tenant prefix registry (tenant-prefix-registry D-4)."""

import pytest

from rdf_persistence.core.domain.exceptions import (
    Conflict,
    InvalidBody,
    InvalidPrefixDeclaration,
    KeyConflict,
    PrefixTaken,
)

pytestmark = pytest.mark.spec("rp-prefix-registry", "A declaration is checked on write")


@pytest.mark.parametrize("field", ["prefix_name", "namespace_iri"])
def test_an_invalid_declaration_is_an_invalid_body_that_names_its_field(field: str) -> None:
    error = InvalidPrefixDeclaration("the declaration is wrong", field=field)
    assert isinstance(error, InvalidBody), "answered as an invalid body"
    assert error.field == field, "the field it names"
    assert str(error) == "the declaration is wrong", "the message is the detail"


def test_a_taken_prefix_is_a_key_conflict_on_prefix_name_that_names_the_prefix() -> None:
    error = PrefixTaken("ex")
    assert isinstance(error, KeyConflict), "a key conflict"
    assert isinstance(error, Conflict), "so a Conflict"
    assert error.field == "prefix_name", "the field in clash"
    assert error.prefix_name == "ex", "the value sent"
    assert str(error) == "the tenant already declares the prefix 'ex'", (
        "the message names the prefix"
    )
