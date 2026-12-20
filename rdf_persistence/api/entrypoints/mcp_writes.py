"""The calls of the MCP write and delete groups: ``create_aggregate``, ``replace_aggregate``, ``move_aggregate`` and ``delete_aggregate`` (mcp-surface D-5).

Each call takes the early check REST takes for the same route, then writes through the services under
it with the caller's guard, never through ``DocumentApi`` (it takes a ``Request``). A move's ceiling is
decided in the core (``Transitions.transition``), not here.
"""

import json
from collections.abc import Mapping
from typing import cast

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregateRead,
    CreateArguments,
    DeleteArguments,
    Deleted,
    MoveArguments,
    ReadArguments,
    ReplaceArguments,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.mcp_calls import read_aggregate
from rdf_persistence.api.entrypoints.mcp_catalogue import (
    CREATE_AGGREGATE,
    DELETE_AGGREGATE,
    MOVE_AGGREGATE,
    REPLACE_AGGREGATE,
    Call,
)
from rdf_persistence.api.entrypoints.router import served_class_of
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class


def _refuse_service_written(kit: ServiceKit, cls: ClassDefinition) -> None:
    """Refuse a class the service writes itself: REST mounts no generic write for it (D-5).

    Raises:
        BadQuery: ``cls`` is written by the service, a stored file included.
    """
    if is_service_written(kit.view, cls, stored_file=stored_file_class(kit.view)):
        raise BadQuery(f"{cls.name} is written by the service, not through the generic writes")


async def _answer(
    kit: ServiceKit,
    caller: VerifiedCaller,
    access: CallerAccess,
    cls: ClassDefinition,
    written: tuple[str, Stored],
) -> AggregateRead:
    """What a write answers: the document as stored, its version and the actions ``caller`` may take on it."""
    iri, (stored, graph, version) = written
    body = await kit.documents.render(stored, graph, cls, JSON)
    return AggregateRead(
        iri=iri,
        class_name=cls.name,
        version=version,
        allowed_actions=kit.policy.allowed_actions(caller, access, iri),
        document=json.loads(body),
    )


async def create_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: CreateArguments
) -> AggregateRead:
    """Create an aggregate of ``arguments.class_name`` from its JSON document, as ``POST`` on the class's route does.

    Raises:
        BadQuery: No served class has the name, or the service writes it itself.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may not modify the tenant.
        InvalidBody: The document breaks the class's shapes.
    """
    paths = {cls.name: (path, cls) for path, cls in kit.documents.aggregates.items()}
    if arguments.class_name not in paths:
        raise BadQuery(f"no served class {arguments.class_name}; it is one of {', '.join(paths)}")
    rp_path, cls = paths[arguments.class_name]
    _refuse_service_written(kit, cls)
    access = await kit.gate.tenant_access(caller, arguments.tenant, Action.MODIFY)
    written = await kit.aggregates.create(
        access.tenant,
        Principal(id=caller.principal),
        cls,
        rp_path,
        json.dumps(arguments.document).encode(),
        JSON,
        represented_as=JSON,
        guard=kit.guard(caller, access),
    )
    return await _answer(kit, caller, access, cls, written)


async def replace_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: ReplaceArguments
) -> AggregateRead:
    """Replace the aggregate at ``arguments.iri`` if it is still at ``arguments.version``, as ``PUT`` does.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller, or its agent, may not modify the aggregate.
        BadQuery: The service writes the aggregate's class itself.
        Conflict: The aggregate is no longer at ``arguments.version``.
        InvalidBody: The document breaks the class's shapes.
    """
    iri = arguments.iri
    access = await kit.gate.check(caller, kit.tenant_iri(arguments.tenant), iri, Action.MODIFY)
    async with kit.checked_session(caller, access) as session:
        cls = await served_class_of(kit, session, iri)
    _refuse_service_written(kit, cls)
    read = await kit.aggregates.replace(
        access.tenant,
        Principal(id=caller.principal),
        cls,
        iri,
        json.dumps(arguments.document).encode(),
        JSON,
        arguments.version,
        represented_as=JSON,
        guard=kit.guard(caller, access),
    )
    return await _answer(kit, caller, access, cls, (iri, read))


async def move_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: MoveArguments
) -> AggregateRead:
    """Move the aggregate at ``arguments.iri`` to ``arguments.target_state`` if it is still at ``arguments.version``, as ``POST …/transitions`` does.

    The edge's roles and the agent's ceiling (``modify``, and ``annotate`` for a comment) are decided
    inside ``Transitions.transition``; a service-written class moves, as REST mounts its move.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller may not read it, is not on the edge's roles, or the agent's ceiling lacks the action.
        BadQuery: The consumer declined the class's move.
        Conflict: The aggregate is no longer at ``arguments.version``, or no edge leads to the state.
        InvalidBody: The edge needs a comment, or the aggregate is under no workflow.
    """
    iri = arguments.iri
    access = await kit.gate.check(caller, kit.tenant_iri(arguments.tenant), iri, Action.READ)
    async with kit.checked_session(caller, access) as session:
        cls = await served_class_of(kit, session, iri)
    if cls.name in kit.declined_moves:
        raise BadQuery(f"the service moves {cls.name} by its own route")
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await collaboration.transition(
            iri, arguments.target_state, if_version=arguments.version, comment=arguments.comment
        )
    return await read_aggregate(kit, caller, ReadArguments(tenant=arguments.tenant, iri=iri))


async def delete_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: DeleteArguments
) -> Deleted:
    """Delete the aggregate at ``arguments.iri`` if it is still at ``arguments.version``, as ``DELETE`` does; no cascade.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller, or its agent, may not delete the aggregate.
        BadQuery: The service writes the aggregate's class itself.
        Conflict: The aggregate is no longer at ``arguments.version``.
        InUse: The class refuses deletion while referred to; the referrers the caller may not read are counted.
    """
    iri = arguments.iri
    access = await kit.gate.check(caller, kit.tenant_iri(arguments.tenant), iri, Action.DELETE)
    async with kit.checked_session(caller, access) as session:
        cls = await served_class_of(kit, session, iri)
    _refuse_service_written(kit, cls)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await kit.aggregates.remove(
            access.tenant,
            Principal(id=caller.principal),
            iri,
            arguments.version,
            cls,
            readable=collaboration.readable_referrers,
            guard=kit.guard(caller, access),
        )
    return Deleted(iri=iri)


# the delete tool is in this map too: the catalogue lists it only when ``allow_deletes`` is on
WRITE_CALLS: Mapping[str, Call] = {
    CREATE_AGGREGATE: cast(Call, create_aggregate),
    REPLACE_AGGREGATE: cast(Call, replace_aggregate),
    MOVE_AGGREGATE: cast(Call, move_aggregate),
    DELETE_AGGREGATE: cast(Call, delete_aggregate),
}
