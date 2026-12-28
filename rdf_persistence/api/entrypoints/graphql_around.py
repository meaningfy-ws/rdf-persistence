"""The toolkit's own root fields of ``Query``, named ``rp…`` (graphql-rest-coverage D-8).

Each field carries its shared call under ``AROUND`` in its ``extensions``, as a mutation carries its
write; the calls module makes it, counted in the request's budget. Imports ``graphql``, so it is
imported only when GraphQL is on.
"""

from collections.abc import Awaitable, Callable, Mapping
from functools import partial
from typing import Any

from graphql import GraphQLArgument, GraphQLField

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.core.domain.base import RpModel

# The key of a field's ``extensions`` that holds its call.
AROUND = "around"
# A shared read, of the caller, the tenant's id in a path and the field's arguments. It is not given
# the request's scope: it runs under the scope's lock, which a method of the scope would wait for.
Read = Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[RpModel]]
# How a field is built for a service; ``None`` when REST does not mount its route there.
Row = Callable[[ServiceKit, Types, RestTypes], GraphQLField | None]

# Each toolkit field by its name.
FIELDS: Mapping[str, Row] = {}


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


async def _dumped(
    read: Read, kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
) -> dict[str, Any]:
    page = await read(kit, caller, tenant, args)
    # each nested model by its own class, so an extension's slots stay
    return page.model_dump(mode="json", serialize_as_any=True, exclude_none=True)
