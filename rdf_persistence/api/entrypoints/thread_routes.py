"""The thread routes of an aggregate: its comments listed, and a comment posted (split-the-api-kit D-7, D-8).

``GET …/{aggregate_id}/comments`` lists what ``Collaboration.thread`` returns for the caller, oldest
first, paged; ``POST`` stores a comment as ``Collaboration.comment`` does. The gate of the ``POST`` is
``annotate``, which refuses before the body is read (B5 DEC-3); the library's own check decides the
rest. Both check the route's class first, through the ``DocumentApi`` they are given, which this
module names for that type only, under ``TYPE_CHECKING`` (D-4's ignored edge). The routes reach the
library only through the kit.
"""

from collections.abc import Mapping
from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING, cast

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.domain.generated.rp_access import RoleLevel
from rdf_persistence.access.services.identity import named_principals
from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.auth import TARGET, Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    CommentRequest,
    PersonName,
    ThreadPage,
)
from rdf_persistence.api.entrypoints.need import ANNOTATE_IT, READ_IT, Need
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_doc_constants import (
    AUTHENTICATED,
    BODY,
    COMMENT_DESCRIPTION,
    IN_A_TENANT,
    TARGET_COMMENT_DESCRIPTION,
    TARGET_THREAD_DESCRIPTION,
    THREAD_DESCRIPTION,
)
from rdf_persistence.api.entrypoints.route_docs import (
    PAGING,
    TARGET_QUERY,
    RouteDocs,
    body,
    media,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.entrypoints.router import read_model, served_class_of
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.api.services.paging import ListRequest, page_request
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.schema.services.schema_families import extension_of

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi
    from rdf_persistence.api.entrypoints.kit import ServiceKit

TARGET_THREAD_ROUTE = (
    "rp-comments"  # under the reserved prefix, so no class's rp_path can clash (D-7)
)
THREAD_REFUSAL = (
    "the comments of an aggregate are listed oldest first; only limit and offset are taken"
)


def thread_docs(tag: str, need: Need) -> RouteDocs:
    """``GET …/{aggregate_id}/comments``: a page of the comments the caller sees, oldest first."""
    page = success(media(ref(ThreadPage.__name__), JSON))
    return route_options(
        "The comments on an aggregate",
        tag,
        (HTTPStatus.OK, page),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY),
        need=need,
        parameters=PAGING,
        description=THREAD_DESCRIPTION,
    )


def comment_docs(tag: str, need: Need) -> RouteDocs:
    """``POST …/{aggregate_id}/comments``: post a comment on the aggregate."""
    posted = success(media(ref(Comment.__name__), JSON), located=True, description="The `Comment`")
    return route_options(
        "Comment on an aggregate",
        tag,
        (HTTPStatus.CREATED, posted),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.CONFLICT, *BODY),
        need=need,
        request=body(ref(CommentRequest.__name__)),
        description=COMMENT_DESCRIPTION,
    )


def target_thread_docs() -> RouteDocs:
    """``GET …/{t}/rp-comments?target=<iri>``: the page ``thread_docs`` describes, of the aggregate the query names."""
    page = success(media(ref(ThreadPage.__name__), JSON))
    return route_options(
        "The comments on an aggregate, by its IRI",
        TenantOpenApi.TAG,
        (HTTPStatus.OK, page),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY),
        need=READ_IT,
        parameters=(TARGET_QUERY, *PAGING),
        description=TARGET_THREAD_DESCRIPTION,
    )


def target_comment_docs() -> RouteDocs:
    """``POST …/{t}/rp-comments?target=<iri>``: post a comment on the aggregate the query names."""
    posted = success(media(ref(Comment.__name__), JSON), located=True)
    return route_options(
        "Comment on an aggregate, by its IRI",
        TenantOpenApi.TAG,
        (HTTPStatus.CREATED, posted),
        (*AUTHENTICATED, *IN_A_TENANT, problem_kinds.BAD_QUERY, problem_kinds.CONFLICT, *BODY),
        need=ANNOTATE_IT,
        parameters=(TARGET_QUERY,),
        request=body(ref(CommentRequest.__name__)),
        description=TARGET_COMMENT_DESCRIPTION,
    )


class ThreadApi:
    """The thread routes of one class of the schema."""

    def __init__(self, documents: "DocumentApi") -> None:
        self._documents = documents
        self._kit = documents._kit

    async def thread(self, paging: "ListRequest", checked: Authorised) -> Response:
        """The page ``paging`` asks of the comments on the aggregate ``checked`` names, oldest first.

        The comments and their order are ``Collaboration.thread``'s own, audience filter included;
        ``total`` counts all of them, taken before the page is cut.

        Raises:
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        async with self._kit.collaboration(checked) as collaboration:
            await self._documents._require_stored(collaboration.session, checked.checked_target)
            comments = await collaboration.thread(checked.checked_target)
            held = await collaboration.roles_held(checked.checked_target)
        shown = comments[paging.offset : paging.offset + paging.limit]
        names = await named_principals(
            self._kit.identity, self._kit.iris, sorted({c.creator for c in shown if c.creator})
        )
        page = ThreadPage(
            comments=shown,
            total=len(comments),
            limit=paging.limit,
            offset=paging.offset,
            authors=[PersonName(principal=p, display_name=n) for p, n in sorted(names.items())],
            audience_roles=self._kit.policy.roles_at(RoleLevel.TENANT, RoleLevel.AGGREGATE),
            caller_roles=sorted(held),
        )
        return model_response(page, as_any=True)

    async def comment(self, request: Request, checked: Authorised, location: str) -> Response:
        """Store the comment of the body on the aggregate ``checked`` names; answer it, with ``location``.

        The answer is the comment as the caller's thread lists it; a comment whose audience leaves
        its author out is not listed there, so it is answered as it was sent. The comment's anchor, if
        the body has one, is stored with it and answered with it.

        Raises:
            UnsupportedMediaType: The body is not JSON.
            ValidationError: The body does not fit ``CommentRequest``, an abstract selector in its
                anchor included.
            InvalidBody: The library refuses the anchor (its source, property or selector) or
                ``fields`` (no extension, a key the extension does not add, a value it refuses).
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        sent = await read_model(request, CommentRequest, self._kit.max_body_bytes)
        target = checked.checked_target
        async with self._kit.collaboration(checked) as collaboration:
            await self._documents._require_stored(collaboration.session, target)
            iri = await collaboration.comment(
                target,
                sent.body_value,
                audience=sent.comment_audience or (),
                references=sent.comment_references or (),
                reply_to=sent.replies_to,
                anchor=sent.anchor,
                fields=sent.fields,
            )
            listed = {c.id: c for c in await collaboration.thread(target)}
        # The library has accepted ``fields``, so the extension's class takes them as they are.
        extension = cast(
            type[Comment],
            self._kit.models.named(extension_of(self._kit.view, Comment.__name__)),
        )
        posted = listed.get(iri) or extension(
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
        return model_response(posted, status=HTTPStatus.CREATED, location=location, as_any=True)


def _paging(request: Request) -> "ListRequest":
    """The paging of the request: ``limit`` and ``offset``, and nothing else but ``target``, which names the aggregate."""
    items = [(k, v) for k, v in request.query_params.multi_items() if k != TARGET]
    return page_request(items, THREAD_REFUSAL)


def add_thread_routes(
    router: APIRouter, gate: Gate, threads: ThreadApi, member: str, rp_path: str
) -> None:
    """``GET`` and ``POST …/{aggregate_id}/comments`` of the class ``threads`` serves at ``rp_path``; ``member`` is its member path."""
    may_read = Depends(gate.need(READ_IT, rp_path))
    may_annotate = Depends(gate.need(ANNOTATE_IT, rp_path))

    async def thread(request: Request, checked: Authorised = may_read) -> Response:
        paging = page_request(request.query_params.multi_items(), THREAD_REFUSAL)
        return await threads.thread(paging, checked)

    async def comment(request: Request, checked: Authorised = may_annotate) -> Response:
        return await threads.comment(request, checked, request.url.path.rstrip("/"))

    thread_docs(rp_path, READ_IT).add_to(router, f"{member}/comments", HTTPMethod.GET, thread)
    comment_docs(rp_path, ANNOTATE_IT).add_to(
        router, f"{member}/comments", HTTPMethod.POST, comment
    )


def add_target_thread_routes(
    router: APIRouter, kit: "ServiceKit", gate: Gate, threads: Mapping[str, ThreadApi]
) -> None:
    """``GET`` and ``POST …/{t}/rp-comments?target=<iri>``: the thread of an aggregate known by its IRI (D-5).

    ``threads`` maps each served ``rp_path`` to its ``ThreadApi``. The gate checks ``read`` or
    ``annotate`` on the target before anything else is read; the class is then found from what is
    stored, and that class's own thread code answers, as its member route does. A target of no
    served class is ``NotFound``, as every other refusal to name it.
    """
    if not threads:  # the thread routes are declined, or the model has no ``Comment``
        return
    classes = {kit.documents.aggregates[rp_path].name: rp_path for rp_path in threads}
    may_read = Depends(gate.target(READ_IT))
    may_annotate = Depends(gate.target(ANNOTATE_IT))

    async def resolved(checked: Authorised) -> tuple[str, ThreadApi]:
        async with kit.checked_session(kit.caller_of(checked), checked.caller_access) as session:
            cls = await served_class_of(kit, session, checked.checked_target)
        if (rp_path := classes.get(cls.name)) is None:
            raise NotFound(f"no served aggregate {checked.checked_target}")
        return rp_path, threads[rp_path]

    async def thread(request: Request, checked: Authorised = may_read) -> Response:
        paging = _paging(request)
        _, api = await resolved(checked)
        return await api.thread(paging, checked)

    async def comment(request: Request, checked: Authorised = may_annotate) -> Response:
        rp_path, api = await resolved(checked)
        aggregate_id = kit.iris.aggregate_id_of(checked.checked_target)
        tenant_path = request.url.path.rstrip("/").rsplit("/", 1)[0]
        return await api.comment(
            request, checked, f"{tenant_path}/{rp_path}/{aggregate_id}/comments"
        )

    path = f"/{kit.settings.tenant_segment}/{{t}}/{TARGET_THREAD_ROUTE}"
    target_thread_docs().add_to(router, path, HTTPMethod.GET, thread)
    target_comment_docs().add_to(router, path, HTTPMethod.POST, comment)
