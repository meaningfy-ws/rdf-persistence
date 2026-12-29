"""What the callers of an aggregate say about it, shared by REST's handlers and the query surfaces (graphql-rest-coverage D-9, D-63).

As the reads of ``surface_around``: REST's handler passes the ``access`` its route's dependency gave
and the ``cls`` of its route. The routes of ``rp-comments`` have no class: the GET passes the
``access`` only, the POST the class of the aggregate its query names. A surface without a route
passes neither.
"""

from collections.abc import Awaitable, Callable, Iterable
from typing import cast

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RoleLevel
from rdf_persistence.access.services.identity import named_principals
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.exceptions import AppliedUnread, CommentUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    CommentRequest,
    PersonName,
    ThreadPage,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_checks import has_assignees
from rdf_persistence.api.entrypoints.router import _read, served_class_of
from rdf_persistence.api.entrypoints.surface_around import every_served, stored_for
from rdf_persistence.api.entrypoints.surface_writes import Written
from rdf_persistence.api.services.paging import page_request
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.schema.services.schema_families import extension_of

# what the comments ask of the caller, on the aggregate; the route's need is built from it
THREAD_ACTION = Action.READ
THREAD_REFUSAL = (
    "the comments of an aggregate are listed oldest first; only limit and offset are taken"
)

# what a comment asks of the caller, on the aggregate; the routes' need is built from it
COMMENT_ACTION = Action.ANNOTATE

# what an assign, a take and a drop ask of the caller, on the aggregate: the library then decides
# who may change the set; the routes' needs are built from it
ASSIGN_ACTION = Action.READ


async def comment_on(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    sent: CommentRequest,
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> Comment:
    """Store ``sent`` as a comment on ``iri``; answer it as the caller's thread lists it.

    A comment whose audience leaves its author out is not listed there, so it is answered as it was
    sent, its anchor and ``fields`` included. ``tenant`` is read only when no ``access`` is given.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, ``stored_for`` refuses
            it, or the comment replied to is not in the thread the caller sees.
        Forbidden: The caller, or its agent, may see the aggregate but not annotate it.
        InvalidBody: The library refuses the anchor (its source, property or selector) or
            ``fields`` (no extension, a key the extension does not add, a value it refuses).
        CommentUnread: The comment is stored, but the read of the thread after it failed.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, COMMENT_ACTION)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, every_served)
        posted = await collaboration.comment(
            iri,
            sent.body_value,
            audience=sent.comment_audience or (),
            references=sent.comment_references or (),
            reply_to=sent.replies_to,
            anchor=sent.anchor,
            fields=sent.fields,
        )
        try:
            listed = {c.id: c for c in await collaboration.thread(iri)}
        except Exception as error:
            raise CommentUnread(_as_sent(kit, iri, posted, sent)) from error
    return listed.get(posted) or _as_sent(kit, iri, posted, sent)


def _as_sent(kit: ServiceKit, target: str, iri: str, sent: CommentRequest) -> Comment:
    """The comment stored at ``iri``, from what was ``sent``: without its author and time."""
    # The library has accepted ``fields``, so the extension's class takes them as they are.
    extension = cast(type[Comment], kit.models.named(extension_of(kit.view, Comment.__name__)))
    return extension(
        **(sent.fields or {}),
        id=iri,
        has_target=target,
        body_value=sent.body_value,
        motivated_by=Motivation.REPLYING if sent.replies_to else Motivation.COMMENTING,
        comment_audience=sent.comment_audience,
        comment_references=sent.comment_references,
        replies_to=sent.replies_to,
        anchor=sent.anchor,
    )


async def thread_of(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    asked: Iterable[tuple[str, str]],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> ThreadPage:
    """One page of the comments on ``iri``, oldest first.

    The comments and their order are ``Collaboration.thread``'s own, audience filter included;
    ``total`` counts all of them, taken before the page is cut. The arguments and the refusals are
    ``surface_around.transitions_of``'s.
    """
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, THREAD_ACTION)
    paging = page_request(asked, THREAD_REFUSAL)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await stored_for(kit, collaboration.session, iri, cls, every_served)
        comments = await collaboration.thread(iri)
        held = await collaboration.roles_held(iri)
    shown = comments[paging.offset : paging.offset + paging.limit]
    names, names_read = await named_principals(
        kit.identity, kit.iris, sorted({c.creator for c in shown if c.creator})
    )
    return ThreadPage(
        comments=shown,
        total=len(comments),
        limit=paging.limit,
        offset=paging.offset,
        authors=[PersonName(principal=p, display_name=n) for p, n in sorted(names.items())],
        audience_roles=kit.policy.roles_at(RoleLevel.TENANT, RoleLevel.AGGREGATE),
        caller_roles=sorted(held),
        caller=caller.principal,
        names_read=names_read,
    )


async def assign_to(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    principals: list[str],
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> Written:
    """Make ``principals`` the assignees of ``iri`` if it is still at ``version``; answer it as it then stands.

    ``Collaboration.assign`` decides who may change the set. ``tenant`` is read only when no
    ``access`` is given.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or it is not of ``cls``;
            with no ``cls``, of no served class under an assignable workflow.
        Forbidden: The caller may not read it, or may not make this change.
        Conflict: The aggregate is no longer at ``version``.
        InvalidBody: A principal is no absolute IRI, or may not read the aggregate.
        AppliedUnread: The change is stored, or was already so, but the read after it failed.
    """

    async def assign(collaboration: Collaboration) -> str:
        return await collaboration.assign(iri, principals, if_version=version)

    return await _reassigned(kit, caller, tenant, iri, assign, access, cls)


async def take(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> Written:
    """Add the caller to the assignees of ``iri``; the rest is ``assign_to``'s, with no version to give."""
    return await _reassigned(kit, caller, tenant, iri, lambda c: c.take(iri), access, cls)


async def drop(  # noqa: PLR0913 -- plain arguments (graphql-rest-coverage D-9)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    access: CallerAccess | None = None,
    cls: ClassDefinition | None = None,
) -> Written:
    """Remove the caller from the assignees of ``iri``; the rest is ``assign_to``'s, with no version to give."""
    return await _reassigned(kit, caller, tenant, iri, lambda c: c.drop(iri), access, cls)


async def _reassigned(  # noqa: PLR0913 -- the arguments of the three, and their change
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    change: Callable[[Collaboration], Awaitable[str]],
    access: CallerAccess | None,
    cls: ClassDefinition | None,
) -> Written:
    """Make ``change``, which answers the new version, and read the aggregate again."""
    if access is None:
        access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, ASSIGN_ACTION)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        if cls is None:
            cls = await served_class_of(kit, collaboration.session, iri)
            if not has_assignees(kit, cls):
                raise NotFound(f"no served aggregate {iri}")
        else:
            await stored_for(kit, collaboration.session, iri, cls, has_assignees)
        version = await change(collaboration)
    try:
        stored = await _read(kit, cls, caller, access, iri)
    except Exception as error:
        raise AppliedUnread(iri, version, cls) from error
    return Written(iri, stored, cls, access)
