"""The toolkit's own root fields of ``Query``, named ``rp…`` (graphql-rest-coverage D-8).

Each field carries its shared call under ``AROUND`` in its ``extensions``, as a mutation carries its
write; the calls module makes it, counted in the request's budget. Imports ``graphql``, so it is
imported only when GraphQL is on.
"""

from collections.abc import Awaitable, Callable, Mapping
from functools import partial
from typing import Any

from graphql import GraphQLArgument, GraphQLField, GraphQLID, GraphQLInt, GraphQLNonNull

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignmentPage,
    TransitionPage,
)
from rdf_persistence.api.entrypoints.graphql_names import ID
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_checks import ASSIGNEES
from rdf_persistence.api.entrypoints.surface_around import (
    assignments_of,
    has_assignments,
    has_transitions,
    transitions_of,
)
from rdf_persistence.core.domain.base import RpModel
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET

# The key of a field's ``extensions`` that holds its call.
AROUND = "around"
# A shared read, of the caller, the tenant's id in a path and the field's arguments. It is not given
# the request's scope: it runs under the scope's lock, which a method of the scope would wait for.
Read = Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[RpModel]]
# How a field is built for a service; ``None`` when REST does not mount its route there.
Row = Callable[[ServiceKit, Types, RestTypes], GraphQLField | None]

# The arguments of a page of what hangs on one aggregate.
_PAGE_OF_ONE = {
    ID: GraphQLArgument(GraphQLNonNull(GraphQLID)),
    LIMIT: GraphQLArgument(GraphQLInt),
    OFFSET: GraphQLArgument(GraphQLInt),
}


def _transitions(kit: ServiceKit, _types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpTransitions``: the moves made of an aggregate, when a served class follows a workflow."""
    if not any(has_transitions(kit, cls) for cls in kit.documents.aggregates.values()):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> TransitionPage:
        return await transitions_of(kit, caller, tenant, args[ID], _paging(args))

    return page_field(rest, TransitionPage, read, _PAGE_OF_ONE)


def _assignments(kit: ServiceKit, types: Types, rest: RestTypes) -> GraphQLField | None:
    """``rpAssignments``: the changes of an aggregate's assignees, unless the family is declined."""
    if ASSIGNEES in types.declined.families or not any(
        has_assignments(kit, cls) for cls in kit.documents.aggregates.values()
    ):
        return None

    async def read(
        kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> AssignmentPage:
        return await assignments_of(kit, caller, tenant, args[ID], _paging(args))

    return page_field(rest, AssignmentPage, read, _PAGE_OF_ONE)


# Each toolkit field by its name.
FIELDS: Mapping[str, Row] = {"rpTransitions": _transitions, "rpAssignments": _assignments}


def around_fields(
    kit: ServiceKit, types: Types, table: Mapping[str, Row]
) -> dict[str, GraphQLField]:
    """The fields of ``table`` that the service of ``kit`` has.

    Raises:
        ValueError: A class of the schema has the name of a type of the toolkit.
    """
    rest = RestTypes(types.names)
    built = ((name, row(kit, types, rest)) for name, row in table.items())
    return {name: field for name, field in built if field is not None}


def page_field(
    rest: RestTypes, model: type[RpModel], read: Read, args: dict[str, GraphQLArgument]
) -> GraphQLField:
    """A nullable field that answers the ``model`` of ``read`` as REST dumps it."""
    return GraphQLField(
        rest.object_of(model), args=args, extensions={AROUND: partial(_dumped, read)}
    )


def _paging(args: Mapping[str, Any]) -> list[tuple[str, str]]:
    """REST's query string for the ``limit`` and ``offset`` of a field."""
    return pairs_of({name: args.get(name) for name in (LIMIT, OFFSET)})


async def _dumped(
    read: Read, kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
) -> dict[str, Any]:
    page = await read(kit, caller, tenant, args)
    # each nested model by its own class, so an extension's slots stay
    return page.model_dump(mode="json", serialize_as_any=True, exclude_none=True)
