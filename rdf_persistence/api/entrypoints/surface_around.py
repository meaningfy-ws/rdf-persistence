"""The reads of what hangs on an aggregate, shared by REST's handlers and the query surfaces (graphql-rest-coverage D-9).

Each answers REST's page model, or what the page is built from. REST's handler passes the ``access``
its route's dependency gave and the ``cls`` of its route; a surface without a route passes neither,
and the read then checks its own action and requires a class REST mounts the route for. ``asked`` is
the query string's pairs, read after the access check, as on a route. Imports neither ``document_api`` nor ``surface_reads``: the
route modules ``document_api`` imports import this one.
"""

from collections.abc import Callable, Iterable

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignmentPage,
    TransitionPage,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.router import HeadReader, served_class_of
from rdf_persistence.api.services.paging import ListRequest, page_request
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import History
from rdf_persistence.core.domain.exceptions import NotFound

# what the moves made ask of the caller, on the aggregate; the route's need is built from it
TRANSITIONS_ACTION = Action.READ
TRANSITIONS_REFUSAL = (
    "the moves of an aggregate are listed oldest first; only limit and offset are taken"
)
ASSIGNMENTS_ACTION = Action.READ
ASSIGNMENTS_REFUSAL = (
    "the changes of the assignees are listed oldest first; only limit and offset are taken"
)
HISTORY_ACTION = Action.READ
HISTORY_REFUSAL = (
    "the history of an aggregate is listed oldest first; only limit and offset are taken"
)


async def stored_for(
    kit: ServiceKit,
    session: HeadReader,
    iri: str,
    cls: ClassDefinition | None,
    mounted: Callable[[ServiceKit, ClassDefinition], bool],
) -> None:
    """The aggregate ``iri`` is stored and of ``cls`` or a class below it; with no ``cls``, of a served class that is ``mounted``.

    Raises:
        NotFound: Nothing is stored at the IRI, or it is of another class.
    """
    if cls is None:
        if not mounted(kit, await served_class_of(kit, session, iri)):
            raise NotFound(f"no served aggregate {iri}")
        return
    heads = await session.heads([iri])
    if not heads or not kit.documents.serves(cls, heads[0].head_types):
        raise NotFound(f"no {cls.name} {iri}")


def has_transitions(kit: ServiceKit, cls: ClassDefinition) -> bool:
    """Whether REST mounts the moves made of ``cls``: it follows a workflow, its own or inherited."""
    return kit.workflows.for_class(cls.name) is not None


async def transitions_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> TransitionPage:
    """One page of the recorded moves of ``iri``, oldest first; ``total`` counts all of them.

    ``tenant`` is the id in a path, read only when no ``access`` is given.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or ``stored_for`` refuses it.
        Forbidden: The caller may see the aggregate but not read it.
        BadQuery: ``asked`` is not ``limit`` and ``offset`` in range.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, TRANSITIONS_ACTION)
    paging = page_request(asked, TRANSITIONS_REFUSAL)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, has_transitions)
        moves = await collaboration.transitions(iri)
    return TransitionPage(
        transitions=moves[paging.offset : paging.offset + paging.limit],
        total=len(moves),
        limit=paging.limit,
        offset=paging.offset,
    )


# REST mounts the changes of the assignees where it mounts the moves made, assignable or not (D-48)
has_assignments = has_transitions


async def assignments_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> AssignmentPage:
    """One page of the changes of the assignees of ``iri``, oldest first; ``total`` counts all of them.

    The arguments and the refusals are ``transitions_of``'s.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, ASSIGNMENTS_ACTION)
    paging = page_request(asked, ASSIGNMENTS_REFUSAL)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, has_assignments)
        changes = await collaboration.assignments(iri)
    return AssignmentPage(
        assignments=changes[paging.offset : paging.offset + paging.limit],
        total=len(changes),
        limit=paging.limit,
        offset=paging.offset,
    )


def every_served(_kit: ServiceKit, _cls: ClassDefinition) -> bool:
    """Whether REST mounts a route every served class has, as the history."""
    return True


async def history_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> tuple[History, ListRequest]:
    """The activities that changed ``iri``, oldest first, and the paging they were read with.

    No page model: REST dumps each activity by its own class, GraphQL as an ``RpActivity``. The
    arguments and the refusals are ``transitions_of``'s.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, HISTORY_ACTION)
    paging = page_request(asked, HISTORY_REFUSAL)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, every_served)
        found = await collaboration.history(iri, limit=paging.limit, offset=paging.offset)
    return found, paging
