"""The slots a listing of a class may filter and sort on take in its descendants' (D-7, DEC-7).

A test-local schema: ``Base`` has two descendants. ``shared`` is declared alike by both, ``only_a`` by one,
and ``clash`` with another range by each.
"""

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.persistence.services.list_request import list_request, sort_keys
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema_structure import (
    family_listable_slots,
    listable_slots,
)

pytestmark = pytest.mark.spec(
    "rp-service-api", "A route serves its class's subclasses as themselves"
)

SCHEMA = """
id: https://example.org/family
name: family
prefixes:
  linkml: https://w3id.org/linkml/
  ex: https://example.org/family/
default_prefix: ex
default_range: string
imports:
  - linkml:types
classes:
  Base:
    attributes:
      label: {}
  A:
    is_a: Base
    attributes:
      shared: {}
      only_a: {}
      clash: {range: string}
  B:
    is_a: Base
    attributes:
      shared: {}
      clash: {range: integer}
  Abstract:
    is_a: Base
    abstract: true
    attributes:
      ghost: {}
  Hides:
    is_a: Base
    attributes:
      hidden:
        annotations:
          internal: "true"
  Shows:
    is_a: Base
    attributes:
      hidden: {}
  Parent:
    attributes:
      kept: {range: string}
      masked: {range: string}
  Narrowing:
    is_a: Parent
    attributes:
      kept: {range: integer}
      masked:
        range: string
        annotations:
          internal: "true"
"""


@pytest.fixture(scope="module")
def view() -> SchemaView:
    return SchemaView(SCHEMA)


@pytest.mark.parametrize(
    ("name", "listed"),
    [
        ("shared", True),
        ("only_a", True),
        ("label", True),
        ("clash", False),
        ("ghost", False),
        ("hidden", False),
    ],
    ids=[
        "agreed",
        "one-descendant",
        "the-class's-own",
        "disagreed-on-range",
        "only-on-an-abstract-descendant",
        "internal-on-one-descendant",
    ],
)
def test_a_family_slot_is_listable_when_every_class_that_has_it_agrees(
    view: SchemaView, name: str, listed: bool
) -> None:
    assert (name in family_listable_slots(view, view.get_class("Base"))) is listed, (
        f"{name} listable on the family"
    )


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "a slot a descendant hides is not filterable",
)
@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "the class's own slot stays filterable",
)
@pytest.mark.parametrize(
    ("name", "kept"),
    [("kept", True), ("masked", False)],
    ids=["other-range-on-descendant", "internal-on-descendant"],
)
def test_the_class_s_own_slot_stays_filterable(view: SchemaView, name: str, kept: bool) -> None:
    parent = view.get_class("Parent")
    family = family_listable_slots(view, parent)
    assert (name in family) is kept, f"{name} a family slot of the class"
    if kept:
        assert family[name].range == listable_slots(view, parent)[name].range, "typed by the class"


@pytest.mark.spec(
    "rp-service-api",
    "A route serves its class's subclasses as themselves",
    "the class's own slot stays filterable",
)
def test_a_filter_and_a_sort_on_the_class_s_own_slot_are_typed_by_the_class(
    view: SchemaView,
) -> None:
    request = list_request([("kept", "not-a-number"), ("sort", "-kept")])
    plan = Listings(view).plan(view.get_class("Parent"), request)
    assert [(c.predicate, c.value) for c in plan.conditions or []] == [
        ("https://example.org/family/kept", "not-a-number")
    ], "the filter is accepted, its value read as the class's string, not the descendant's integer"
    assert plan.sort_by == "https://example.org/family/kept", "the sort is accepted"
    assert plan.descending, "downwards, as asked"


def test_a_class_without_descendants_keeps_its_own_listable_slots(view: SchemaView) -> None:
    own = listable_slots(view, view.get_class("A"))
    assert family_listable_slots(view, view.get_class("A")).keys() == own.keys(), "the same names"
    assert "clash" in own, "a slot of its own, whatever the siblings declare"


def test_the_sort_keys_of_the_family_hold_its_agreed_slots(view: SchemaView) -> None:
    keys = sort_keys(view, view.get_class("Base"))
    assert {"only_a", "-only_a"} <= set(keys), "a descendant's slot, both ways"
    assert "clash" not in keys, "a disagreed slot is no sort key"
