"""The calls of the MCP write and delete groups: ``create_aggregate``, ``replace_aggregate``, ``move_aggregate`` and ``delete_aggregate`` (mcp-surface D-5).

Each maps its argument model on the shared call of ``surface_writes``, which checks and writes, and
answers what was stored as the served class.
"""

import json
from collections.abc import Mapping
from typing import cast

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints import surface_writes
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
from rdf_persistence.core.domain.media import JSON


async def _answer(
    kit: ServiceKit, caller: VerifiedCaller, written: surface_writes.Written
) -> AggregateRead:
    """What a write answers: the document as stored, its version and the actions ``caller`` may take on it."""
    iri, (stored, graph, version), cls, access = written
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
    """``surface_writes.create_aggregate``, answered."""
    written = await surface_writes.create_aggregate(
        kit, caller, arguments.tenant, arguments.class_name, arguments.document
    )
    return await _answer(kit, caller, written)


async def replace_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: ReplaceArguments
) -> AggregateRead:
    """``surface_writes.replace_aggregate``, answered."""
    written = await surface_writes.replace_aggregate(
        kit, caller, arguments.tenant, arguments.iri, arguments.version, arguments.document
    )
    return await _answer(kit, caller, written)


async def move_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: MoveArguments
) -> AggregateRead:
    """``surface_writes.move_aggregate``, answered by a fresh read: the new state may change the actions."""
    await surface_writes.move_aggregate(
        kit,
        caller,
        arguments.tenant,
        arguments.iri,
        arguments.version,
        arguments.target_state,
        arguments.comment,
    )
    return await read_aggregate(
        kit, caller, ReadArguments(tenant=arguments.tenant, iri=arguments.iri)
    )


async def delete_aggregate(
    kit: ServiceKit, caller: VerifiedCaller, arguments: DeleteArguments
) -> Deleted:
    """``surface_writes.delete_aggregate``, answered."""
    iri = await surface_writes.delete_aggregate(
        kit, caller, arguments.tenant, arguments.iri, arguments.version
    )
    return Deleted(iri=iri)


# the delete tool is in this map too: the catalogue lists it only when ``allow_deletes`` is on
WRITE_CALLS: Mapping[str, Call] = {
    CREATE_AGGREGATE: cast(Call, create_aggregate),
    REPLACE_AGGREGATE: cast(Call, replace_aggregate),
    MOVE_AGGREGATE: cast(Call, move_aggregate),
    DELETE_AGGREGATE: cast(Call, delete_aggregate),
}
