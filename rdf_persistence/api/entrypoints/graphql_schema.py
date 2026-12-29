"""The GraphQL schema of a service, built from its model at start-up (gated-sparql-graphql D-7).

No root field has a resolver of its own: the calls module hands one to the execution
(``field_resolver``), which answers the fields below from the JSON too. Only a field the JSON alone
does not answer has its own, as ``RpChange.aggregate``. The mutation type is there only when a write
setting is on; the subscription type is always there. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING

from graphql import (
    GraphQLArgument,
    GraphQLField,
    GraphQLID,
    GraphQLInt,
    GraphQLInterfaceType,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLSchema,
    GraphQLString,
    validate_schema,
)
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.api.entrypoints.graphql_around import (
    FIELDS,
    Row,
    added_fields,
    around_fields,
)
from rdf_persistence.api.entrypoints.graphql_mutations import mutation_type
from rdf_persistence.api.entrypoints.graphql_names import Names, owner_of, type_name
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_search import ACROSS
from rdf_persistence.api.entrypoints.graphql_subscription import activity_type, subscription_type
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.graphql_where import Conditions
from rdf_persistence.api.entrypoints.route_checks import NOTHING_DECLINED, Declined
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.kit import ServiceKit

# Every root field of the toolkit by its name.
TOOLKIT_FIELDS: Mapping[str, Row] = {**FIELDS, **ACROSS}


def _page_type(name: str, item: GraphQLObjectType | GraphQLInterfaceType) -> GraphQLObjectType:
    count = GraphQLField(GraphQLNonNull(GraphQLInt))
    items = GraphQLField(GraphQLNonNull(GraphQLList(GraphQLNonNull(item))))
    cursor = GraphQLField(GraphQLString)
    counts = {"total": count, "limit": count, "offset": count}
    return GraphQLObjectType(name, {"items": items, **counts, "next_cursor": cursor})


def query_fields(
    served: list[ClassDefinition], toolkit: Iterable[str] = ()
) -> dict[str, tuple[ClassDefinition, bool]]:
    """Each query field's class, and whether it answers a page: what the schema and resolver share.

    Raises:
        ValueError: Two classes would share one query field, or a class one of the ``toolkit``'s.
    """
    names = Names(dict.fromkeys(toolkit, "a query field of the toolkit"))
    found: dict[str, tuple[ClassDefinition, bool]] = {}
    for cls in served:
        name = type_name(cls)
        name = name[:1].lower() + name[1:]
        for field, is_page in ((name, False), (f"{name}Page", True)):
            found[names.claim(field, f"a query field of {owner_of(cls)}")] = cls, is_page
    return found


def build_schema(
    kit: "ServiceKit",
    declined: Declined = NOTHING_DECLINED,
    table: Mapping[str, Row] = TOOLKIT_FIELDS,
) -> GraphQLSchema:
    """The schema of the classes ``kit`` serves, names as ``graphql_names`` maps them.

    ``declined`` is the route families and file classes the consumer declined, already checked;
    ``table`` is the toolkit's own root fields.

    Raises:
        ValueError: A class or slot name GraphQL cannot carry, or two that would share one name, or
            a schema graphql-core refuses.
    """
    served = list(kit.documents.aggregates.values())
    types = Types(kit.view, served, declined)
    by_iri = {"id": GraphQLArgument(GraphQLNonNull(GraphQLID))}
    conditions = Conditions(kit.view, types.names)
    activity = activity_type(types)
    # one per schema: it claims the names of its types
    rest = RestTypes(types.names, {Activity: activity}, added_fields(types, activity))
    around = around_fields(kit, types, rest, table)
    query: dict[str, GraphQLField] = {}
    for field, (cls, is_page) in query_fields(served, around).items():
        # nullable: a refused page is null beside the other root fields' answers
        if is_page:
            page = types.names.claim(f"{type_name(cls)}Page", f"the page of {owner_of(cls)}")
            listing = conditions.arguments_of(cls)
            query[field] = GraphQLField(_page_type(page, types.of_class(cls)), args=listing)
        else:
            query[field] = GraphQLField(types.of_class(cls), args=by_iri)
    mutation = mutation_type(kit, types, rest)
    schema = GraphQLSchema(
        query=GraphQLObjectType("Query", {**query, **around}),
        mutation=mutation,
        subscription=subscription_type(activity),
        types=types.objects,
    )
    if faults := validate_schema(schema):
        raise ValueError("GraphQL refuses the schema: " + "; ".join(f.message for f in faults))
    return schema
