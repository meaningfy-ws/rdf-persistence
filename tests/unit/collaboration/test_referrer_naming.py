"""``named``: a referrer stored with several types is named once per slot, as its most specific class (D-9, S8)."""

import pytest

from rdf_persistence.collaboration.services.referrer_naming import named
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA, shelf_iri

pytestmark = pytest.mark.spec(
    "rp-reverse-references",
    "A session lists the referrers of a resource",
    "a referrer stored with two types",
)

VIEW = load_schema(TOY_SCHEMA)
SHELF = shelf_iri(1)
UNKNOWN = "https://elsewhere.org/ns#Thing"
HAS_PART = VIEW.get_uri(VIEW.get_slot("has_part"), expand=True)


def row(class_name: str) -> ReferrerRow:
    iri = UNKNOWN if class_name == UNKNOWN else VIEW.get_uri(class_name, expand=True)
    return ReferrerRow(referrer=SHELF, referrer_class=iri, predicate=HAS_PART)


@pytest.mark.parametrize(
    ("types", "expected"),
    [
        pytest.param(("Shelf", "StudyShelf"), {"StudyShelf"}, id="S8-the-parent-first"),
        pytest.param(("StudyShelf", "Shelf"), {"StudyShelf"}, id="S8-the-child-first"),
        pytest.param(("Shelf",), {"Shelf"}, id="one-type-keeps-its-class"),
        pytest.param(
            ("Shelf", UNKNOWN), {"Shelf"}, id="a-type-the-schema-does-not-know-is-dropped"
        ),
        pytest.param((UNKNOWN,), {UNKNOWN}, id="only-unknown-types-are-kept"),
    ],
)
def test_a_referrer_stored_with_several_types_is_named_once_as_its_most_specific(types, expected):
    items = named(VIEW, [row(t) for t in types])

    assert {c for _, c, _ in items} == expected, f"the class of {types}"
    assert len(items) == 1, "one item for the one slot"
    assert {r for r, _, _ in items} == {SHELF}, "the referrer"
