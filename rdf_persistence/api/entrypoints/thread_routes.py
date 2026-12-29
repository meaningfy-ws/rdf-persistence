"""The thread routes of an aggregate: its comments listed, and a comment posted (split-the-api-kit D-7, D-8).

``GET …/{aggregate_id}/comments`` lists what ``Collaboration.thread`` returns for the caller, oldest
first, paged; ``POST`` stores a comment as ``Collaboration.comment`` does. The gate of the ``POST`` is
``annotate``, which refuses before the body is read (B5 DEC-3); the library's own check decides the
rest. The route's class is checked first, by the calls shared with the query surfaces
(``surface_collaboration``); it comes from the ``DocumentApi`` the routes are given, which this module
names for that type only, under ``TYPE_CHECKING`` (D-4's ignored edge). The routes reach the library
only through the kit.
"""

from collections.abc import Mapping
from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.api.entrypoints import problem_kinds
from rdf_persistence.api.entrypoints.auth import TARGET, Gate
from rdf_persistence.api.entrypoints.exceptions import CommentUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    CommentRequest,
    ThreadPage,
)
from rdf_persistence.api.entrypoints.need import Need, Scope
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
from rdf_persistence.api.entrypoints.surface_collaboration import (
    COMMENT_ACTION,
    THREAD_ACTION,
    comment_on,
    thread_of,
)
from rdf_persistence.api.entrypoints.tenant_openapi import TenantOpenApi
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi
    from rdf_persistence.api.entrypoints.kit import ServiceKit

TARGET_THREAD_ROUTE = (
    "rp-comments"  # under the reserved prefix, so no class's rp_path can clash (D-7)
)
SEE_THREAD = Need(Scope.AGGREGATE, THREAD_ACTION)
POST_COMMENT = Need(Scope.AGGREGATE, COMMENT_ACTION)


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
        need=SEE_THREAD,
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
        need=POST_COMMENT,
        parameters=(TARGET_QUERY,),
        request=body(ref(CommentRequest.__name__)),
        description=TARGET_COMMENT_DESCRIPTION,
    )


class ThreadApi:
    """The thread routes of one class of the schema."""

    def __init__(self, documents: "DocumentApi") -> None:
        self._documents = documents
        self._kit = documents._kit

    async def thread(self, request: Request, checked: Authorised) -> Response:
        """The page ``request`` asks of the comments on the aggregate ``checked`` names, oldest first.

        The page is ``thread_of``'s.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        return await _thread(self._kit, request, checked, self._documents._cls)

    async def comment(self, request: Request, checked: Authorised, location: str) -> Response:
        """Store the comment of the body on the aggregate ``checked`` names; answer it, with ``location``.

        The write and the answer are ``comment_on``'s; when the read after the write fails, the
        read's error is answered.

        Raises:
            UnsupportedMediaType: The body is not JSON.
            ValidationError: The body does not fit ``CommentRequest``, an abstract selector in its
                anchor included.
            InvalidBody: The library refuses the anchor or ``fields``.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        sent = await read_model(request, CommentRequest, self._kit.max_body_bytes)
        try:
            posted = await comment_on(
                self._kit,
                self._kit.caller_of(checked),
                checked.caller_access.tenant,
                checked.checked_target,
                sent,
                access=checked.caller_access,
                cls=self._documents._cls,
            )
        except CommentUnread as unread:
            assert unread.__cause__ is not None, "it is raised from the read's error"
            raise unread.__cause__  # noqa: B904 -- the read's own error, with the cause it has
        return model_response(posted, status=HTTPStatus.CREATED, location=location, as_any=True)


async def _thread(
    kit: "ServiceKit", request: Request, checked: Authorised, cls: ClassDefinition | None
) -> Response:
    """The page of comments ``request`` asks for; with no ``cls`` the query's ``target`` names the aggregate, of any served class."""
    asked = request.query_params.multi_items()
    page = await thread_of(
        kit,
        kit.caller_of(checked),
        checked.caller_access.tenant,
        checked.checked_target,
        asked if cls else [(k, v) for k, v in asked if k != TARGET],
        access=checked.caller_access,
        cls=cls,
    )
    return model_response(page, as_any=True)


def add_thread_routes(
    router: APIRouter, gate: Gate, threads: ThreadApi, member: str, rp_path: str
) -> None:
    """``GET`` and ``POST …/{aggregate_id}/comments`` of the class ``threads`` serves at ``rp_path``; ``member`` is its member path."""
    may_read = Depends(gate.need(SEE_THREAD, rp_path))
    may_annotate = Depends(gate.need(POST_COMMENT, rp_path))

    async def thread(request: Request, checked: Authorised = may_read) -> Response:
        return await threads.thread(request, checked)

    async def comment(request: Request, checked: Authorised = may_annotate) -> Response:
        return await threads.comment(request, checked, request.url.path.rstrip("/"))

    thread_docs(rp_path, SEE_THREAD).add_to(router, f"{member}/comments", HTTPMethod.GET, thread)
    comment_docs(rp_path, POST_COMMENT).add_to(
        router, f"{member}/comments", HTTPMethod.POST, comment
    )


def add_target_thread_routes(
    router: APIRouter, kit: "ServiceKit", gate: Gate, threads: Mapping[str, ThreadApi]
) -> None:
    """``GET`` and ``POST …/{t}/rp-comments?target=<iri>``: the thread of an aggregate known by its IRI (D-5).

    ``threads`` maps each served ``rp_path`` to its ``ThreadApi``. The gate checks ``read`` or
    ``annotate`` on the target before anything else is read; the class is then found from what is
    stored, and the target is answered as that class's member route answers. A target of no
    served class is ``NotFound``, as every other refusal to name it.
    """
    if not threads:  # the thread routes are declined, or the model has no ``Comment``
        return
    classes = {kit.documents.aggregates[rp_path].name: rp_path for rp_path in threads}
    may_read = Depends(gate.target(SEE_THREAD))
    may_annotate = Depends(gate.target(POST_COMMENT))

    async def resolved(checked: Authorised) -> tuple[str, ThreadApi]:
        async with kit.checked_session(kit.caller_of(checked), checked.caller_access) as session:
            cls = await served_class_of(kit, session, checked.checked_target)
        if (rp_path := classes.get(cls.name)) is None:
            raise NotFound(f"no served aggregate {checked.checked_target}")
        return rp_path, threads[rp_path]

    async def thread(request: Request, checked: Authorised = may_read) -> Response:
        return await _thread(kit, request, checked, None)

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
