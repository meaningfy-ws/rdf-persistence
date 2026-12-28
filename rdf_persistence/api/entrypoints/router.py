"""The generic router's face (PD-13, PD-14).

The face is what the route modules share: ``limited_body``, ``read_model`` and the readers of an
aggregate's version. The tenant, transaction, document, reach, workflow and aggregate routes are in
``tenant_routes``, ``transaction_routes``, ``document_api``, ``reach_api``, ``workflow_routes`` and
``aggregate_routes``; the router itself is built in ``route_assembly`` and the queries of the reach
routes are in ``reach_queries``. This module imports no route module, so ``prefix_routes`` imports
``read_model`` from it at the top.

The routes are built when the service is installed, from the schema as it is then: a class added to the
model and a restart add its routes. Each route names the action it needs (PD-9); the access check runs
as a dependency, so a refused request never reaches the route's own code. Writes carry the version
of what they replace in ``If-Match`` (428 without, 409 when stale).
"""

from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Protocol

from fastapi import Request
from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import WriteOperation
from rdf_persistence.api.entrypoints.negotiation import request_media_type
from rdf_persistence.core.domain.exceptions import NotFound, PayloadTooLarge, StoredDataInvalid
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import CONTENT_LENGTH, CONTENT_TYPE, JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class HeadReader(Protocol):
    """What ``served_class_of`` asks of a checked session: the heads of the aggregates at some IRIs."""

    async def heads(self, iris: Sequence[str]) -> list[AggregateHead]: ...


async def served_class_of(kit: "ServiceKit", session: HeadReader, iri: str) -> ClassDefinition:
    """The served class of the aggregate at ``iri``, from the types its graph's head records.

    Raises:
        NotFound: Nothing is stored at ``iri``, or no served class meets its types (the tenant
            root's IRI, which the gate admits and no aggregate route serves).
    """
    return class_of_head(kit, next(iter(await session.heads([iri])), None), iri)


def class_of_head(kit: "ServiceKit", head: AggregateHead | None, iri: str) -> ClassDefinition:
    """As ``served_class_of``, for the ``head`` read of the aggregate at ``iri``; none: nothing is stored."""
    if head is None:
        raise NotFound(f"no served aggregate {iri}")
    try:
        return kit.documents.served_class(head.head_types)
    except StoredDataInvalid:
        raise NotFound(f"no served aggregate {iri}") from None


def _last_segment(path_or_iri: str) -> str:
    return path_or_iri.rstrip("/").rsplit("/", 1)[-1]


def _media_type_of(operation: WriteOperation) -> str | None:
    """The media type string of an operation's body, as the model carries its enum values (D-7); none when absent."""
    return None if operation.content_type is None else str(operation.content_type)


def body_too_large(limit: int) -> PayloadTooLarge:
    """The refusal of a body of more than ``limit`` bytes."""
    return PayloadTooLarge(f"a body holds at most {limit} bytes")


async def limited_stream(request: Request, limit: int) -> AsyncIterator[bytes]:
    """The chunks of the request's body, if it is at most ``limit`` bytes.

    A ``Content-Length`` over the limit is refused before a byte is read, and a body without one
    (chunked) is refused as soon as it has outgrown the limit.

    Raises:
        PayloadTooLarge: The body is larger than ``limit``.
    """
    refusal = body_too_large(limit)
    declared = request.headers.get(CONTENT_LENGTH, "")
    if declared.isdigit() and int(declared) > limit:
        raise refusal
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise refusal
        yield chunk


async def limited_body(request: Request, limit: int) -> bytes:
    """The body of the request, if it is at most ``limit`` bytes; ``limited_stream`` joined."""
    return b"".join([chunk async for chunk in limited_stream(request, limit)])


async def read_model[M: BaseModel](request: Request, model: type[M], limit: int) -> M:
    """The JSON body of the request as a ``model``.

    Raises:
        UnsupportedMediaType: The body is not JSON.
        PayloadTooLarge: The body is larger than ``limit`` bytes.
        ValidationError: The body is not valid JSON, or does not fit the model (pydantic's).
    """
    request_media_type(request.headers.get(CONTENT_TYPE), (JSON,))
    return model.model_validate_json(await limited_body(request, limit))


async def _read(
    kit: "ServiceKit", cls: ClassDefinition, caller: VerifiedCaller, access: CallerAccess, iri: str
) -> Stored:
    """The aggregate ``iri`` as stored, read in the caller's checked session."""
    principal, guard = Principal(id=caller.principal), kit.guard(caller, access)
    return await kit.aggregates.read(access.tenant, principal, iri, cls, guard=guard)


def _version_reader(
    kit: "ServiceKit", cls: ClassDefinition, caller: VerifiedCaller, access: CallerAccess, iri: str
) -> Callable[[], Awaitable[str]]:
    """A read of the version ``iri`` has now, in the caller's checked session, for ``If-Match`` to match."""

    async def current() -> str:
        return (await _read(kit, cls, caller, access, iri))[2]

    return current


def _operation_marker(request: Request) -> Callable[[int | None], None]:
    """Sets ``request.state.operation_index`` to an index, or removes it for ``None`` (PD-13)."""

    def mark(index: int | None) -> None:
        if index is not None:
            request.state.operation_index = index
        elif hasattr(request.state, "operation_index"):
            del request.state.operation_index

    return mark
