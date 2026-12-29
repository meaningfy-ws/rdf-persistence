"""One GraphQL request run for a caller (gated-sparql-graphql D-8): its bounds and its resolvers.

The client's document is untrusted: ``graphql_bounds`` checks it first. Then the resolvers read and
write through the request's ``RequestScope`` (``graphql_scope``). No HTTP here: the route maps the
errors. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from functools import partial
from inspect import isawaitable
from typing import Any, NamedTuple

from graphql import (
    DocumentNode,
    ExecutionResult,
    GraphQLResolveInfo,
    GraphQLSchema,
    OperationType,
    get_operation_ast,
)
from graphql import execute as run_document

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.graphql_answers import Mutated
from rdf_persistence.api.entrypoints.graphql_around import AROUND
from rdf_persistence.api.entrypoints.graphql_bounds import (
    bound_variables,
    checked_document,
    dry_run,
    refusals,
)
from rdf_persistence.api.entrypoints.graphql_mutations import WRITE
from rdf_persistence.api.entrypoints.graphql_names import FOLLOWS, JSON_KEY
from rdf_persistence.api.entrypoints.graphql_scope import RequestScope
from rdf_persistence.api.entrypoints.kit import ServiceKit


def _resolve(source: Any, info: GraphQLResolveInfo[Any], **args: Any) -> Any:
    """Every field's resolver: a root field reads or writes, a served class's IRI is followed, the rest is the JSON's."""
    scope: RequestScope = info.context
    if info.path.prev is None and source is None:  # a subscription's root has its event as source
        return _root(scope, info, args)
    extensions = info.parent_type.fields[info.field_name].extensions
    value = source.get(extensions.get(JSON_KEY, info.field_name))
    target = extensions.get(FOLLOWS)
    if target is None or value is None:
        return value
    if isinstance(value, list):
        return [scope.followed(target, item) for item in value]
    return scope.followed(target, value)


def _root(scope: RequestScope, info: GraphQLResolveInfo[Any], args: dict[str, Any]) -> Any:
    """A root field: a mutation writes, a toolkit field makes its shared call, any other reads."""
    extensions = info.parent_type.fields[info.field_name].extensions
    if info.parent_type is info.schema.mutation_type:
        return scope.write(extensions[WRITE], args, str(info.path.key))
    if read := extensions.get(AROUND):
        return scope.run(partial(read, scope._kit, scope._caller, scope._tenant, args))
    return scope.root(info.field_name, args)


class Operation(NamedTuple):
    """A subscription to run: its document, already checked against ``schema``, and its request."""

    schema: GraphQLSchema
    document: DocumentNode
    request: GraphqlRequest


async def execute(
    kit: ServiceKit,
    schema: GraphQLSchema,
    caller: VerifiedCaller,
    tenant: str,
    request: GraphqlRequest,
) -> ExecutionResult | Operation:
    """The answer to ``request`` for ``caller`` on the tenant whose id in a path is ``tenant``.

    A subscription is not run: once checked it is returned as an ``Operation``, for its messages.
    A refused document answers ``errors`` and no data. A resolver's error is in ``errors`` with the
    toolkit's (or an unexpected) exception as its ``original_error``; its field is null.

    Raises:
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may read nothing in the tenant.
        PayloadTooLarge: With a write setting on, a query or a subscription has more than
            ``max_query_bytes`` of ``variables``.
    """
    access = await kit.gate.entry(caller, tenant)
    settings = kit.toolkit.graphql
    document, errors = checked_document(schema, request, settings)
    if document is None or errors:
        return ExecutionResult(None, errors)
    asked = get_operation_ast(document, request.operationName)
    bound_variables(asked, request, settings)
    kind = asked and asked.operation
    if asked and (errors := refusals(schema, document, asked, request, kit.toolkit.limits)):
        return ExecutionResult(None, errors)
    if kind is OperationType.SUBSCRIPTION:
        return Operation(schema, document, request)
    async with kit.checked_session(caller, access) as session:
        scope = RequestScope(kit, caller, access, session, tenant)
        result = run_document(
            schema,
            document,
            context_value=scope,
            variable_values=request.variables,
            operation_name=request.operationName,
            field_resolver=_resolve,
        )
        answer = await result if isawaitable(result) else result
    if kind is not OperationType.MUTATION:
        return answer
    return Mutated(answer, scope.applied, partial(dry_run, schema, document, request))
