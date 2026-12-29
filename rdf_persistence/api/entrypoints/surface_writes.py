"""The writes the query surfaces share (graphql-read-write D-7): create, replace, update, move and delete.

Each takes the early check REST takes for the same route, then writes through the services under it with
the caller's guard, never through ``DocumentApi`` (it takes a ``Request``). A move's ceiling is decided
in the core (``Transitions.transition``), not here.

``expected`` is the class the surface names the aggregate by: one stored as neither it nor a class
below it is ``NotFound``, as on a REST path.
"""

import json
from typing import Any, NamedTuple

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.exceptions import AppliedUnread
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.router import HeadReader, class_of_head
from rdf_persistence.api.entrypoints.surface_limits import (
    STALE,
    changed_document,
    compact,
    require_sendable,
)
from rdf_persistence.core.domain.exceptions import BadQuery, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class


class Written(NamedTuple):
    """What a write left stored, with what a surface needs to answer it."""

    iri: str
    stored: Stored
    cls: ClassDefinition  # the served class
    access: CallerAccess  # as the write's early check answered it


def _refuse_service_written(kit: ServiceKit, cls: ClassDefinition) -> None:
    """Refuse a class the service writes itself: REST mounts no generic write for it (mcp-surface D-5).

    Raises:
        BadQuery: ``cls`` is written by the service, a stored file included.
    """
    if is_service_written(kit.view, cls, stored_file=stored_file_class(kit.view)):
        raise BadQuery(f"{cls.name} is written by the service, not through the generic writes")


async def _served_class(
    kit: ServiceKit,
    session: HeadReader,
    iri: str,
    expected: ClassDefinition | None,
) -> ClassDefinition:
    """``served_class_of``, once the stored class of ``iri`` is ``expected`` or below it (D-7).

    The stored class, since the served one is never a class without a path.

    Raises:
        NotFound: Nothing served is at ``iri``, or it is not an ``expected``.
    """
    heads = await session.heads([iri])
    cls = class_of_head(kit, next(iter(heads), None), iri)
    if expected is not None:
        stored = kit.documents.rendered_class(heads[0].head_types, cls)
        if expected.name not in kit.view.class_ancestors(stored.name):
            raise NotFound(f"no served aggregate {iri}")
    return cls


async def _modifiable(
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    expected: ClassDefinition | None,
) -> tuple[CallerAccess, ClassDefinition]:
    """The early check of a replace and of an update: the caller's access and the served class.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller, or its agent, may not modify the aggregate.
        BadQuery: The service writes the aggregate's class itself.
    """
    access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, Action.MODIFY)
    async with kit.checked_session(caller, access) as session:
        cls = await _served_class(kit, session, iri, expected)
    _refuse_service_written(kit, cls)
    return access, cls


async def create_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, tenant: str, class_name: str, body: dict[str, Any]
) -> Written:
    """Create an aggregate of ``class_name`` from its JSON document, as ``POST`` on the class's route does.

    Raises:
        BadQuery: No served class has the name, or the service writes it itself.
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may not modify the tenant.
        PayloadTooLarge: The document is over ``max_body_bytes``, as a GraphQL request that names one
            variable twice can make it.
        InvalidBody: The document breaks the class's shapes.
    """
    paths = {cls.name: (path, cls) for path, cls in kit.documents.aggregates.items()}
    if class_name not in paths:
        raise BadQuery(f"no served class {class_name}; it is one of {', '.join(paths)}")
    rp_path, cls = paths[class_name]
    _refuse_service_written(kit, cls)
    access = await kit.gate.tenant_access(caller, tenant, Action.MODIFY)
    data = compact(body)
    require_sendable(kit, data)
    iri, stored = await kit.aggregates.create(
        access.tenant,
        Principal(id=caller.principal),
        cls,
        rp_path,
        data,
        JSON,
        represented_as=JSON,
        guard=kit.guard(caller, access),
    )
    return Written(iri, stored, cls, access)


async def replace_aggregate(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    body: dict[str, Any],
    expected: ClassDefinition | None = None,
) -> Written:
    """Replace the aggregate at ``iri`` if it is still at ``version``, as ``PUT`` does.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller, or its agent, may not modify the aggregate.
        BadQuery: The service writes the aggregate's class itself.
        Conflict: The aggregate is no longer at ``version``.
        InvalidBody: The document breaks the class's shapes.
    """
    access, cls = await _modifiable(kit, caller, tenant, iri, expected)
    stored = await kit.aggregates.replace(
        access.tenant,
        Principal(id=caller.principal),
        cls,
        iri,
        json.dumps(body).encode(),
        JSON,
        version,
        represented_as=JSON,
        guard=kit.guard(caller, access),
    )
    return Written(iri, stored, cls, access)


async def update_aggregate(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    body: dict[str, Any],
    expected: ClassDefinition | None = None,
) -> Written:
    """Change the slots ``body`` names of the aggregate at ``iri`` if it is still at ``version`` (D-8).

    Raises:
        As ``replace_aggregate``; also InvalidBody for a key that is no slot, Forbidden for a key
        naming a hidden slot, and PayloadTooLarge if the changed document is over ``max_body_bytes``,
        so that a ``PUT`` could not send it.
    """
    access, cls = await _modifiable(kit, caller, tenant, iri, expected)
    async with kit.checked_session(caller, access) as session:
        found = await session.get_graph(iri)
    # a stale version is a conflict, whatever the size of a document its caller has not read
    if version == found[2]:
        require_sendable(kit, await changed_document(kit, iri, cls, found, body))
    stored = await kit.aggregates.update(
        access.tenant,
        Principal(id=caller.principal),
        cls,
        iri,
        body,
        # a version newer than the document measured must not be written unmeasured
        version if version == found[2] else STALE,
        guard=kit.guard(caller, access),
    )
    return Written(iri, stored, cls, access)


async def move_aggregate(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    to: str,
    comment: str | None = None,
    expected: ClassDefinition | None = None,
) -> Written:
    """Move the aggregate at ``iri`` to the state ``to`` if it is still at ``version``, as ``POST …/transitions`` does.

    The edge's roles and the agent's ceiling (``modify``, and ``annotate`` for a comment) are decided
    inside ``Transitions.transition``; a service-written class moves, as REST mounts its move.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller may not read it, is not on the edge's roles, or the agent's ceiling lacks the action.
        BadQuery: The consumer declined the class's move.
        Conflict: The aggregate is no longer at ``version``, or no edge leads to the state.
        InvalidBody: The edge needs a comment, or the aggregate is under no workflow.
        AppliedUnread: The move is stored, but the read after it failed.
    """
    access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, Action.READ)
    async with kit.checked_session(caller, access) as session:
        cls = await _served_class(kit, session, iri, expected)
    if cls.name in kit.declined_moves:
        raise BadQuery(f"the service moves {cls.name} by its own route")
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        moved = await collaboration.transition(iri, to, if_version=version, comment=comment)
    try:
        async with kit.checked_session(caller, access) as session:
            stored = await session.get_graph(iri)
    except Exception as error:
        raise AppliedUnread(iri, moved, cls) from error
    return Written(iri, stored, cls, access)


async def delete_aggregate(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    expected: ClassDefinition | None = None,
    *,
    cascade: bool = False,
) -> str:
    """Delete the aggregate at ``iri`` if it is still at ``version``, as ``DELETE`` does.

    ``cascade`` deletes a collection's members too, as ``?cascade=members`` does; the caller of this
    offers it for a collection class only.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no served aggregate.
        Forbidden: The caller, or its agent, may not delete the aggregate.
        BadQuery: The service writes the aggregate's class itself, or, with ``cascade``, a member's.
        Conflict: The aggregate is no longer at ``version``.
        InUse: The class refuses deletion while referred to; the referrers the caller may not read are counted.
    """
    access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, Action.DELETE)
    async with kit.checked_session(caller, access) as session:
        cls = await _served_class(kit, session, iri, expected)
    _refuse_service_written(kit, cls)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        if cascade:  # each member's delete right is checked inside
            await collaboration.delete_cascade(iri, version)
        else:
            await kit.aggregates.remove(
                access.tenant,
                Principal(id=caller.principal),
                iri,
                version,
                cls,
                readable=collaboration.readable_referrers,
                guard=kit.guard(caller, access),
            )
    return iri
