"""The workflow routes of an aggregate: its recorded moves and the move itself (split-the-api-kit D-3).

``WorkflowApi`` serves the ``DocumentApi`` it is given and reaches its kit, its class, ``_response``,
``_require_stored`` and ``_version_of`` through it; this module names ``document_api`` for that type
only, under ``TYPE_CHECKING`` (D-4's ignored edge).
"""

from http import HTTPMethod
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.aggregate_openapi import AggregateOpenApi
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    TransitionRequest,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import READ_IT, Need, Scope
from rdf_persistence.api.entrypoints.negotiation import (
    IF_MATCH,
    accepted_media_type,
    matched_version,
)
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_checks import follows_workflow
from rdf_persistence.api.entrypoints.router import _read, read_model
from rdf_persistence.api.entrypoints.surface_around import TRANSITIONS_ACTION, transitions_of
from rdf_persistence.core.domain.media import ACCEPT

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi

# the gate asks read; the edge's roles then decide, inside ``Collaboration.transition`` (DEC-2)
MOVE = Need(READ_IT.scope, READ_IT.action, extra="; the transition's roles decide")
SEE_MOVES = Need(Scope.AGGREGATE, TRANSITIONS_ACTION)


class WorkflowApi:
    """The transitions routes of one class of the schema (DEC-5)."""

    def __init__(self, documents: "DocumentApi") -> None:
        self._documents = documents
        self._kit = documents._kit

    async def transitions(self, request: Request, checked: Authorised) -> Response:
        """One page of the recorded moves of the aggregate ``checked`` names, oldest first (DEC-9).

        The page is ``transitions_of``'s. The answer is JSON, ``Accept`` is not negotiated.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        page = await transitions_of(
            self._kit,
            self._kit.caller_of(checked),
            checked.caller_access.tenant,
            checked.checked_target,
            request.query_params.multi_items(),
            access=checked.caller_access,
            cls=self._documents._cls,
        )
        return model_response(page)

    async def transition(
        self, request: Request, caller: VerifiedCaller, checked: Authorised
    ) -> Response:
        """Move the aggregate ``checked`` names to the body's state, if ``If-Match`` is current.

        The edge, its roles and its comment are ``Collaboration.transition``'s own (DEC-2); the route
        asks only ``read`` and answers the document as a read renders it, with its new ``ETag``.

        Raises:
            NotAcceptable: ``Accept`` is neither JSON nor JSON-LD.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        documents = self._documents
        access, iri = checked.caller_access, checked.checked_target
        media_type = accepted_media_type(request.headers.get(ACCEPT))
        expected = await matched_version(
            request.headers.get(IF_MATCH),
            documents._version_of(caller, access, iri),
        )
        body = await read_model(request, TransitionRequest, self._kit.max_body_bytes)
        async with self._kit.collaboration(checked) as collaboration:
            await documents._require_stored(collaboration.session, iri)
            await collaboration.transition(
                iri, body.target_state, if_version=expected, comment=body.comment
            )
        read = await _read(self._kit, documents._cls, caller, access, iri)
        return await documents._response(read, iri, media_type)


def add_workflow_routes(  # noqa: PLR0913 -- the router, the kit, the gate, the class's api and documents, its member path and rp_path
    router: APIRouter,
    kit: ServiceKit,
    gate: Gate,
    cls: ClassDefinition,
    api: "DocumentApi",
    docs: AggregateOpenApi,
    member: str,
    rp_path: str,
    *,
    declined: bool = False,
) -> None:
    """``POST`` and ``GET …/{aggregate_id}/transitions`` for a class that follows a workflow, its own or inherited (DEC-5).

    The gate is ``read``: the edge's roles decide inside ``Collaboration.transition`` (DEC-2).
    ``declined`` leaves the ``POST`` to the consumer's own route; the ``GET`` history stays.
    """
    if not follows_workflow(kit, cls):
        return
    as_caller = Depends(gate.caller)
    may_move = Depends(gate.need(MOVE, rp_path))
    may_read = Depends(gate.need(SEE_MOVES, rp_path))

    async def transition(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_move,
    ) -> Response:
        return await api.transition(request, caller, checked)

    async def transitions(request: Request, checked: Authorised = may_read) -> Response:
        return await api.transitions(request, checked)

    if not declined:
        docs.transition(MOVE).add_to(router, f"{member}/transitions", HTTPMethod.POST, transition)
    docs.transitions(SEE_MOVES).add_to(router, f"{member}/transitions", HTTPMethod.GET, transitions)
