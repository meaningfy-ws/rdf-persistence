"""The thread routes of an aggregate: its comments listed, and a comment posted (split-the-api-kit D-7, D-8).

``GET …/{aggregate_id}/comments`` lists what ``Collaboration.thread`` returns for the caller, oldest
first, paged; ``POST`` stores a comment as ``Collaboration.comment`` does. The gate of the ``POST`` is
``annotate``, which refuses before the body is read (B5 DEC-3); the library's own check decides the
rest. Both check the route's class first, through the ``DocumentApi`` they are given, which this
module names for that type only, under ``TYPE_CHECKING`` (D-4's ignored edge). The routes reach the
library only through the kit.
"""

from http import HTTPMethod, HTTPStatus
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.domain.generated.rp_access import Action, RoleLevel
from rdf_persistence.access.services.identity import named_principals
from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    CommentRequest,
    PersonName,
    ThreadPage,
)
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.route_doc_constants import AUTHENTICATED, BODY, IN_A_TENANT
from rdf_persistence.api.entrypoints.route_docs import (
    PAGING,
    RouteDocs,
    body,
    media,
    ref,
    route_options,
    success,
)
from rdf_persistence.api.entrypoints.router import read_model
from rdf_persistence.api.services.paging import page_request
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.core.domain.media import JSON

if TYPE_CHECKING:
    from rdf_persistence.api.entrypoints.document_api import DocumentApi

THREAD_REFUSAL = (
    "the comments of an aggregate are listed oldest first; only limit and offset are taken"
)


def thread_docs(tag: str) -> RouteDocs:
    """``GET …/{aggregate_id}/comments``: a page of the comments the caller sees, oldest first."""
    page = success(media(ref(ThreadPage.__name__), JSON))
    return route_options(
        "The comments on an aggregate",
        tag,
        (HTTPStatus.OK, page),
        (*AUTHENTICATED, *IN_A_TENANT, problems.BAD_QUERY),
        parameters=PAGING,
    )


def comment_docs(tag: str) -> RouteDocs:
    """``POST …/{aggregate_id}/comments``: post a comment on the aggregate."""
    posted = success(media(ref(Comment.__name__), JSON), located=True)
    return route_options(
        "Comment on an aggregate",
        tag,
        (HTTPStatus.CREATED, posted),
        (*AUTHENTICATED, *IN_A_TENANT, problems.CONFLICT, *BODY),
        request=body(ref(CommentRequest.__name__)),
    )


class ThreadApi:
    """The thread routes of one class of the schema."""

    def __init__(self, documents: "DocumentApi") -> None:
        self._documents = documents
        self._kit = documents._kit

    async def thread(self, request: Request, checked: Authorised) -> Response:
        """One page of the comments on the aggregate ``checked`` names, oldest first.

        The comments and their order are ``Collaboration.thread``'s own, audience filter included;
        ``total`` counts all of them, taken before the page is cut.

        Raises:
            BadQuery: The query string is not ``limit`` and ``offset`` in range.
            NotFound: No aggregate of the route's class is stored at the IRI.
        """
        paging = page_request(request.query_params.multi_items(), THREAD_REFUSAL)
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
        return model_response(page)

    async def comment(self, request: Request, checked: Authorised) -> Response:
        """Store the comment of the body on the aggregate ``checked`` names; answer it.

        The answer is the comment as the caller's thread lists it; a comment whose audience leaves
        its author out is not listed there, so it is answered as it was sent. The comment's anchor, if
        the body has one, is stored with it and answered with it.

        Raises:
            UnsupportedMediaType: The body is not JSON.
            ValidationError: The body does not fit ``CommentRequest``, an abstract selector in its
                anchor included.
            InvalidBody: The library refuses the anchor (its source, property or selector).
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
            )
            listed = {c.id: c for c in await collaboration.thread(target)}
        posted = listed.get(iri) or Comment(
            id=iri,
            has_target=target,
            body_value=sent.body_value,
            motivated_by=Motivation.REPLYING if sent.replies_to else Motivation.COMMENTING,
            comment_audience=sent.comment_audience,
            comment_references=sent.comment_references,
            replies_to=sent.replies_to,
            anchor=sent.anchor,
        )
        return model_response(
            posted, status=HTTPStatus.CREATED, location=request.url.path.rstrip("/")
        )


def add_thread_routes(
    router: APIRouter, gate: Gate, api: "DocumentApi", member: str, rp_path: str
) -> None:
    """``GET`` and ``POST …/{aggregate_id}/comments`` of the class ``api`` serves at ``rp_path``; ``member`` is its member path."""
    threads = ThreadApi(api)
    may_read = Depends(gate.aggregate(rp_path, Action.READ))
    may_annotate = Depends(gate.aggregate(rp_path, Action.ANNOTATE))

    async def thread(request: Request, checked: Authorised = may_read) -> Response:
        return await threads.thread(request, checked)

    async def comment(request: Request, checked: Authorised = may_annotate) -> Response:
        return await threads.comment(request, checked)

    thread_docs(rp_path).add_to(router, f"{member}/comments", HTTPMethod.GET, thread)
    comment_docs(rp_path).add_to(router, f"{member}/comments", HTTPMethod.POST, comment)
