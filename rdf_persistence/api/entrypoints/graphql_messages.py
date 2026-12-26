"""A subscription's messages: one GraphQL result per activity of a feed (graphql-read-write D-13).

No HTTP here: the route checks the document, starts the feed and writes the wire. Imports
``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from inspect import isawaitable
from typing import NamedTuple, cast

from graphql import DocumentNode, ExecutionResult, GraphQLSchema
from graphql import execute as run_document

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.graphql_calls import _RequestScope, _resolve
from rdf_persistence.api.entrypoints.graphql_subscription import activity_value
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.collaboration.services.referrer_naming import classes_by_iri
from rdf_persistence.events.services.event_stream import MayRead, Signal
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.visible_part import visible_part


class Operation(NamedTuple):
    """A subscription to run: its document, already checked against ``schema``, and its request."""

    schema: GraphQLSchema
    document: DocumentNode
    request: GraphqlRequest


def _readable_by(kit: ServiceKit, caller: VerifiedCaller, access: CallerAccess) -> MayRead:
    return lambda iri: kit.policy.may(caller, access, iri, Action.READ)


async def activity_messages(
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    operation: Operation,
    feed: AsyncIterator[Activity | Signal],
) -> AsyncGenerator[tuple[str, ExecutionResult] | Signal]:
    """For each activity of ``feed``, its IRI and the result of ``operation``; a signal as it is.

    Access to the tenant whose id in a path is ``tenant`` is read again for each activity, and one
    with nothing the caller may read gives no message. Each result has its own session and counts
    its own reads. Closing this generator closes ``feed``, which is an async generator.

    Raises:
        NotFound: The tenant is no longer visible to the caller.
        Forbidden: The caller, or its agent, may no longer read the tenant.
    """
    classes = classes_by_iri(kit.view)
    async with aclosing(cast("AsyncGenerator[Activity | Signal]", feed)) as items:
        async for item in items:
            if isinstance(item, str):
                yield item
                continue
            access = await kit.gate.tenant_access(caller, tenant, Action.READ)
            seen = visible_part(item, _readable_by(kit, caller, access))
            if seen is None:
                continue
            async with kit.checked_session(caller, access) as session:
                result = run_document(
                    operation.schema,
                    operation.document,
                    root_value={"activities": activity_value(classes, seen)},
                    context_value=_RequestScope(kit, caller, access, session),
                    variable_values=operation.request.variables,
                    operation_name=operation.request.operationName,
                    field_resolver=_resolve,
                )
                if isawaitable(result):
                    result = await result
            yield seen.id, result
