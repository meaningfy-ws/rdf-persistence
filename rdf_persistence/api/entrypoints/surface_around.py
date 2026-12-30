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
from rdf_persistence.api.entrypoints import reach_queries
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssignmentPage,
    CollectionPage,
    MemberPage,
    ReferrerPage,
    TransitionPage,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_checks import follows_workflow, is_collection
from rdf_persistence.api.entrypoints.router import HeadReader, served_class_of
from rdf_persistence.api.services.paging import ListRequest, page_request
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import History
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.schema.services.schema_structure import LABEL
from rdf_persistence.schema.services.vocabulary import predicate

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
REFERRERS_ACTION = Action.READ
COLLECTIONS_ACTION = Action.READ
COLLECTIONS_REFUSAL = (
    "the collections of an aggregate are listed by IRI; only limit and offset are taken"
)
MEMBERS_ACTION = Action.READ
# on the tenant, not on an aggregate: the need ``READ_TENANT``
ASSIGNABLE_ACTION = Action.READ
ASSIGNABLE_REFUSAL = (
    "the assignable principals are sorted by principal; only limit and offset are taken"
)


async def stored_for(
    kit: ServiceKit,
    session: HeadReader,
    iri: str,
    cls: ClassDefinition | None,
    mounted: Callable[[ServiceKit, ClassDefinition], bool],
) -> ClassDefinition:
    """``cls``, when the stored aggregate ``iri`` is of it or of a class below it; with no ``cls``, its served class, which is ``mounted``.

    Raises:
        NotFound: Nothing is stored at the IRI, or it is of another class.
    """
    if cls is None:
        if mounted(kit, found := await served_class_of(kit, session, iri)):
            return found
        raise NotFound(f"no served aggregate {iri}")
    heads = await session.heads([iri])
    if not heads or not kit.documents.serves(cls, heads[0].head_types):
        raise NotFound(f"no {cls.name} {iri}")
    return cls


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
        await stored_for(kit, collaboration.session, iri, cls, follows_workflow)
        moves = await collaboration.transitions(iri)
    return TransitionPage(
        transitions=moves[paging.offset : paging.offset + paging.limit],
        total=len(moves),
        limit=paging.limit,
        offset=paging.offset,
    )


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
        await stored_for(kit, collaboration.session, iri, cls, follows_workflow)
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


async def referrers_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> ReferrerPage:
    """One page of the aggregates that refer to ``iri`` (PD-6).

    The page, ``total`` and ``hidden_count`` are ``Collaboration.referrer_page``'s own: the slice of
    ``Collaboration.referrers`` (DEC-5), with the counts of the whole answer. With ``with=label`` in
    ``asked``, each item of the page that states a label carries it, read in one query for the
    page's items only (D-3). The other arguments and the refusals are ``transitions_of``'s.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, REFERRERS_ACTION)
    labelled, paging = reach_queries.referrer_query(asked)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, every_served)
        listed, total = await collaboration.referrer_page(
            iri, offset=paging.offset, limit=paging.limit
        )
        shown = listed.referrers or []
        if labelled:
            labels = await collaboration.session.root_texts(
                sorted({r.referrer for r in shown}), predicate(LABEL)
            )
            shown = [r.model_copy(update={"referrer_label": labels.get(r.referrer)}) for r in shown]
    return ReferrerPage(
        referrers=shown,
        total=total,
        limit=paging.limit,
        offset=paging.offset,
        hidden_count=listed.hidden_count,
    )


async def collections_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> CollectionPage:
    """One page of the collections that hold ``iri``, by name or by rule.

    The collections, ``by_rule`` and ``hidden_count`` are ``Collaboration.collections_of``'s own
    (DEC-4); ``total`` counts those listed, taken before the page is cut. The arguments and the
    refusals are ``transitions_of``'s.

    Raises:
        StoredDataInvalid: A stored collection holds a rule the schema no longer accepts.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, COLLECTIONS_ACTION)
    paging = page_request(asked, COLLECTIONS_REFUSAL)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, every_served)
        listed = await collaboration.collections_of(iri)
        heads = await collaboration.session.heads(listed.member_iris or [])
    items = reach_queries.collection_items(kit.view, kit.iris, listed, heads)
    return CollectionPage(
        collections=items[paging.offset : paging.offset + paging.limit],
        total=len(items),
        limit=paging.limit,
        offset=paging.offset,
        hidden_count=listed.hidden_count,
    )


async def members_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> MemberPage:
    """One page of the stored members of a collection, its ``items`` their heads: no document is read. Refusals as ``transitions_of``."""
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, MEMBERS_ACTION)
    deep, limit, offset = reach_queries.member_query(asked)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, is_collection)
        listed = await collaboration.members(iri, deep=deep)
        heads = await collaboration.session.heads(listed.member_iris or [])
    return MemberPage(
        items=heads[offset : offset + limit],
        total=len(heads),
        limit=limit,
        offset=offset,
        hidden_count=listed.hidden_count or 0,
    )


async def assignable_in(
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
) -> AssignablePage:
    """One page of the principals of the tenant who may be assigned, sorted by principal, with who asks.

    ``tenant`` is the id in a path, read only when no ``access`` is given.

    Raises:
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller may see the tenant but not read it.
        BadQuery: ``asked`` is not ``limit`` and ``offset`` in range.
    """
    if access is None:
        iri = kit.tenant_iri(tenant)
        access = await kit.gate.check(caller, iri, iri, ASSIGNABLE_ACTION)
    paging = page_request(asked, ASSIGNABLE_REFUSAL)
    page = await kit.assignable(access, paging.limit, paging.offset)
    page.caller = caller.principal  # ``access`` does not hold it
    return page
