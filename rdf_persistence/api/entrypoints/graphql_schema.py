"""The GraphQL schema of a service, built from its model at start-up (gated-sparql-graphql D-7).

No field has a resolver: the calls module attaches it at execution (``root_value``,
``field_resolver``). There is no mutation and no subscription type. Imports ``graphql``, so it is
imported only when GraphQL is on.
"""

from typing import TYPE_CHECKING

from graphql import (
    GraphQLArgument,
    GraphQLField,
    GraphQLID,
    GraphQLInputField,
    GraphQLInputObjectType,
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

from rdf_persistence.api.entrypoints.graphql_names import Names, owner_of, type_name
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.graphql_where import Conditions

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.kit import ServiceKit


def _page_type(name: str, item: GraphQLObjectType | GraphQLInterfaceType) -> GraphQLObjectType:
    count = GraphQLField(GraphQLNonNull(GraphQLInt))
    items = GraphQLField(GraphQLNonNull(GraphQLList(GraphQLNonNull(item))))
    return GraphQLObjectType(
        name, {"items": items, "total": count, "limit": count, "offset": count}
    )


def query_fields(served: list[ClassDefinition]) -> dict[str, tuple[ClassDefinition, bool]]:
    """Each query field's class, and whether it answers a page: what the schema and resolver share.

    Raises:
        ValueError: Two classes would share one query field.
    """
    names = Names()
    found: dict[str, tuple[ClassDefinition, bool]] = {}
    for cls in served:
        name = type_name(cls)
        name = name[:1].lower() + name[1:]
        for field, is_page in ((name, False), (f"{name}Page", True)):
            found[names.claim(field, f"a query field of {owner_of(cls)}")] = cls, is_page
    return found


def build_schema(kit: "ServiceKit") -> GraphQLSchema:
    """The read-only schema of the classes ``kit`` serves, names as ``graphql_names`` maps them.

    Raises:
        ValueError: A class or slot name GraphQL cannot carry, or two that would share one name, or
            a schema graphql-core refuses.
    """
    served = list(kit.documents.aggregates.values())
    types = Types(kit.view, served)
    text = GraphQLNonNull(GraphQLString)
    pair = {"name": GraphQLInputField(text), "value": GraphQLInputField(text)}
    filters = GraphQLArgument(GraphQLList(GraphQLNonNull(GraphQLInputObjectType("Filter", pair))))
    by_iri = {"id": GraphQLArgument(GraphQLNonNull(GraphQLID))}
    listing = {
        "filter": filters,
        "limit": GraphQLArgument(GraphQLInt),
        "offset": GraphQLArgument(GraphQLInt),
    }
    query: dict[str, GraphQLField] = {}
    for field, (cls, is_page) in query_fields(served).items():
        # nullable: a refused page is null beside the other root fields' answers
        if is_page:
            page = types.names.claim(f"{type_name(cls)}Page", f"the page of {owner_of(cls)}")
            query[field] = GraphQLField(_page_type(page, types.of_class(cls)), args=listing)
        else:
            query[field] = GraphQLField(types.of_class(cls), args=by_iri)
    conditions = Conditions(kit.view, types.names)
    for cls in served:
        conditions.where_of(cls)
        conditions.order_of(cls)
    schema = GraphQLSchema(
        query=GraphQLObjectType("Query", query), types=[*types.objects, *conditions.types]
    )
    if faults := validate_schema(schema):
        raise ValueError("GraphQL refuses the schema: " + "; ".join(f.message for f in faults))
    return schema
