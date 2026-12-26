"""The subscription's types, and the value an activity gives them (graphql-read-write D-12)."""

from datetime import UTC, datetime
from typing import Any, cast

import pytest
from graphql import GraphQLInterfaceType, GraphQLSchema, print_type, validate_schema

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_names import CLASS_KEY
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.graphql_subscription import activity_value
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Add,
    Generation,
    Invalidation,
    Remove,
    Replace,
)
from rdf_persistence.schema.services.schema_families import concrete_members
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition
from tests.toy_service import ToyService
from tests.unit.api.graphql_kit import named_kit

pytestmark = pytest.mark.spec(
    "rp-graphql-surface",
    "A client follows a tenant's changes over GraphQL",
    "a change arrives with its aggregate",
)

WHEN = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
ACT, ANN, ONE, TWO = "urn:activity", "urn:ann", "urn:one", "urn:two"


@pytest.fixture(scope="module")
def kit() -> ServiceKit:
    return ToyService().kit


@pytest.fixture(scope="module")
def schema(kit: ServiceKit) -> GraphQLSchema:
    return build_schema(kit)


@pytest.mark.parametrize(
    "printed",
    [
        "type Subscription {\n  activities: RpActivity\n}",
        "type RpActivity {\n  id: ID!\n  kind: String!\n  at: String\n  who: [ID!]!\n"
        "  changed: [RpChange!]!\n}",
        "type RpChange {\n  id: ID!\n  class_name: String\n  version: String\n"
        "  aggregate: RpAggregate\n}",
        "interface RpAggregate {\n  id: ID!\n  version: String\n}",
    ],
    ids=lambda printed: printed.split()[1],
)
def test_the_schema_has_the_subscription_types(schema: GraphQLSchema, printed: str) -> None:
    named = schema.get_type(printed.split()[1])
    assert named is not None, "in the schema"
    assert print_type(named) == printed, "as D-12 prints it"


def test_the_aggregates_and_no_owned_part_implement_rp_aggregate(
    kit: ServiceKit, schema: GraphQLSchema
) -> None:
    interface = cast(GraphQLInterfaceType, schema.get_type("RpAggregate"))
    served = kit.documents.aggregates
    expected = {m for cls in served.values() for m in concrete_members(kit.view, str(cls.name))}
    assert {t.name for t in schema.get_possible_types(interface)} == expected, "aggregates only"
    assert validate_schema(schema) == [], "a schema graphql-core accepts"


def test_an_aggregate_is_the_object_of_its_class(schema: GraphQLSchema) -> None:
    interface = cast(GraphQLInterfaceType, schema.get_type("RpAggregate"))
    assert interface.resolve_type is not None
    value = {CLASS_KEY: "SpecialIssue"}
    found = interface.resolve_type(value, cast(Any, None), interface)
    assert found == "SpecialIssue", "the class it was rendered as"


@pytest.mark.parametrize("name", ["RpActivity", "RpChange", "RpAggregate", "Subscription"])
def test_a_class_named_like_a_subscription_type_stops_the_build(name: str) -> None:
    with pytest.raises(ValueError, match="set `rp_graphql_name` on it"):
        build_schema(named_kit(f"classes: {{{name}: {{}}}}"))


def made(entity: str, version: str, class_iri: str | None = None) -> Generation:
    return Generation(
        activity=ACT, at_time=WHEN, entity=entity, entity_version=version, entity_class=class_iri
    )


def ended(entity: str, version: str, class_iri: str | None = None) -> Invalidation:
    return Invalidation(
        activity=ACT, at_time=WHEN, entity=entity, entity_version=version, entity_class=class_iri
    )


def change(entity: str, class_name: str | None, version: str | None) -> dict[str, str | None]:
    return {"id": entity, "class_name": class_name, "version": version}


def activities(book: str) -> list[tuple[Activity, list[dict[str, str | None]]]]:
    """Each activity with the changes it gives; ``book`` is the IRI of the class ``Book``."""
    return [
        (Add(id=ACT, generations=[made(ONE, "1", book)]), [change(ONE, "Book", "1")]),
        (
            Replace(
                id=ACT,
                generations=[made(ONE, "2", book)],
                invalidations=[ended(ONE, "1", book)],
            ),
            [change(ONE, "Book", "2")],
        ),
        (
            Transition(id=ACT, used_resource=ONE, generations=[made(ONE, "2", "urn:no-class")]),
            [change(ONE, None, "2")],
        ),
        (Remove(id=ACT, invalidations=[ended(ONE, "1")]), [change(ONE, None, None)]),
        (
            Replace(
                id=ACT,
                generations=[made(TWO, "2", book)],
                invalidations=[ended(ONE, "1", book), ended(TWO, "1", book)],
            ),
            [change(TWO, "Book", "2"), change(ONE, "Book", None)],
        ),
    ]


@pytest.mark.parametrize(
    "case", range(5), ids=["add", "replace", "unknown-class", "remove", "two-aggregates"]
)
def test_an_activity_gives_its_kind_and_its_changes(kit: ServiceKit, case: int) -> None:
    activity, changed = activities(kit.view.get_uri("Book", expand=True))[case]
    value = activity_value(kit.view, activity)
    assert (value["id"], value["kind"]) == (ACT, type(activity).__name__), "named by its class"
    assert value["changed"] == changed, "one change per entity, the removals last"


@pytest.mark.parametrize(
    ("activity", "at", "who"),
    [
        (Add(id=ACT, ended_at_time=WHEN, was_associated_with=[ANN]), "2026-01-02T03:04:05Z", [ANN]),
        (Add(id=ACT), None, []),
    ],
    ids=["stated", "unstated"],
)
def test_an_activity_says_when_and_who(
    kit: ServiceKit, activity: Activity, at: str | None, who: list[str]
) -> None:
    value = activity_value(kit.view, activity)
    assert (value["at"], value["who"]) == (at, who), "as REST writes them"
