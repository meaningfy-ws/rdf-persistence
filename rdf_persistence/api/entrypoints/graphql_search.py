"""The root fields that read across classes: ``rpLookup`` and ``rpSearch`` (graphql-rest-coverage D-8, D-14).

The arguments have the names of the kit call's parameters, and the kit refuses each bound with
REST's problem. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Mapping
from typing import Any

from graphql import (
    GraphQLArgument,
    GraphQLField,
    GraphQLInt,
    GraphQLList,
    GraphQLNonNull,
    GraphQLString,
)

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import LookupPage, SearchPage
from rdf_persistence.api.entrypoints.graphql_around import Row, page_field
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET

_LOOKUP = {
    "text": GraphQLArgument(GraphQLNonNull(GraphQLString)),
    "types": GraphQLArgument(GraphQLList(GraphQLNonNull(GraphQLString))),
    LIMIT: GraphQLArgument(GraphQLInt),
}
_SEARCH = {
    **_LOOKUP,
    "lang": GraphQLArgument(GraphQLString),
    OFFSET: GraphQLArgument(GraphQLInt),
}


def _lookup(_kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField:
    """``rpLookup``: the aggregates a text finds by IRI, label or lookup slot, best match first."""

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> LookupPage:
        return await kit.lookup(tenant, caller, **_given(args))

    return page_field(rest, LookupPage, read, _LOOKUP)


def _search(_kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField:
    """``rpSearch``: a page of the aggregates that hold every word of a text, best match first."""

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> SearchPage:
        return await kit.search(tenant, caller, **_given(args))

    return page_field(rest, SearchPage, read, _SEARCH)


# Each field by its name; always there, as REST mounts both routes for every service.
ACROSS: Mapping[str, Row] = {"rpLookup": _lookup, "rpSearch": _search}


def _given(args: Mapping[str, Any]) -> dict[str, Any]:
    """The arguments the client gave, so that the kit's defaults stand for a ``null`` too.

    Raises:
        BadQuery: ``types`` is empty, which no query string can say.
    """
    pairs_of(args)  # only for its refusal of an empty list
    return {name: value for name, value in args.items() if value is not None}
