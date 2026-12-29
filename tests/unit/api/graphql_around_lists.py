"""The lists of what hangs on an aggregate, asked of GraphQL and of REST, and the scenes that fill them."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from graphql import GraphQLObjectType, get_named_type

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.testkit import FakeIdentity
from tests.scene import Scene
from tests.toy_service import ADA, body_of, nesting_shelf
from tests.unit.api.graphql_writes import library, made
from tests.unit.api.transition_scene import move

# each field of a page of what hangs on a book, and the last part of REST's path for it
MOVES = ("rpTransitions", "transitions")
ASSIGNMENTS = ("rpAssignments", "assignments")
HISTORY = ("rpHistory", "history")
REFERRERS = ("rpReferrers", "referrers")
COLLECTIONS = ("rpCollections", "collections")
MEMBERS = ("rpMembers", "members")  # of a shelf: a book has none
COMMENTS = ("rpComments", "comments")
LISTS = pytest.mark.parametrize(
    ("field", "path"),
    [MOVES, ASSIGNMENTS, HISTORY, REFERRERS, COLLECTIONS, MEMBERS, COMMENTS],
    ids=["moves", "assigned", "history", "referrers", "collections", "members", "comments"],
)


def list_query(field: str, keys: str) -> str:
    return (
        "query($id: ID!, $limit: Int, $offset: Int)"
        f" {{ {field}(id: $id, limit: $limit, offset: $offset) {keys} }}"
    )


def every_key(kind: Any) -> str:
    """The selection of every key of ``kind``, at every level, but for ``aggregate``, which REST has not."""
    named = get_named_type(kind)
    if not isinstance(named, GraphQLObjectType):
        return ""
    keys = (f"{k} {every_key(f.type)}" for k, f in named.fields.items() if k != "aggregate")
    return f"{{ {' '.join(keys)} }}"


async def by_rest(
    scene: Scene, path: str, of: str = "", who: str = ADA, **paging: int | str
) -> httpx.Response:
    """REST's list ``path`` of the scene's book, or of the shelf ``of``."""
    url = f"{scene.tenant}/shelves/{of.rsplit('/', 1)[1]}" if of else scene.book
    return await scene.http.get(f"{url}/{path}", params=paging, headers=scene.headers(who))


async def shelf_for(scene: Scene, path: str) -> str:
    """A new shelf when only a collection has the list ``path``; empty for the scene's book."""
    return await made(scene, "shelves", body_of(nesting_shelf())) if path == MEMBERS[1] else ""


async def moved_twice(scene: Scene) -> str:
    """ada sends the scene's book to review and back with a comment, whose IRI this answers."""
    sent = await move(scene, ADA, {"target_state": "in_review"}, scene.book_etag)
    back = {"target_state": "draft", "comment": "chapter 3 is missing"}
    returned = await move(scene, ADA, back, sent.headers["etag"])
    assert returned.status_code == 200, returned.text
    return (await by_rest(scene, "transitions")).json()["transitions"][1]["transition_comment"]


@asynccontextmanager
async def commented() -> AsyncIterator[Scene]:
    """The scene's book with an anchored comment of ada, and one with a severity for librarians, as ada is, only."""
    async with library() as scene:
        ada = AccountSummary(account_id=ADA, user_name=ADA, active=True)
        scene.service.kit.identity = FakeIdentity([ada], names={ADA: "Ada Lovelace"})
        anchor = {
            "has_source": scene.book_iri,
            "anchored_property": "http://purl.org/dc/terms/description",
            "has_selector": {"type": "TextQuoteSelector", "exact_text": "a third"},
        }
        for body in (
            {"body_value": "Which third?", "anchor": anchor},
            {
                "body_value": "Cite this",
                "comment_audience": ["librarian"],
                "comment_references": [scene.book_iri],
                "fields": {"severity": "major"},
            },
        ):
            await made(scene, f"books/{scene.book_iri.rsplit('/', 1)[1]}/comments", body)
        yield scene
