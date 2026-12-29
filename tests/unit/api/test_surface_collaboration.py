"""The comment the callers of the shared call store: its need, its target and what it answers (graphql-rest-coverage D-9, D-74)."""

from collections.abc import AsyncIterator
from typing import Any

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.exceptions import CommentUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import CommentRequest
from rdf_persistence.api.entrypoints.surface_collaboration import comment_on
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound, StoreUnavailable
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment
from rdf_persistence.schema.services.vocabulary import HAS_TARGET
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene, commenting_rules, grant_role
from tests.toy_mcp import tenant_of
from tests.toy_service import ADA, ToyService, assert_problem, principal_of
from tests.unit.api.transition_scene import assign, unread_after_write

pytestmark = pytest.mark.spec("rp-graphql-surface", "GraphQL writes comments and assignments")
MEMBER_THREAD = pytest.mark.spec("rp-service-api", "The router serves an aggregate's thread")
TARGET_THREAD = pytest.mark.spec("rp-service-api", "The router serves a thread by its target's IRI")
HELLO = CommentRequest(body_value="Check the dates")


class UnreadStore(FakeStore):
    """A ``FakeStore`` that, once ``armed``, answers no read of a thread after the next update."""

    armed = False
    updated = False

    async def update(self, dataset: str, sparql: str) -> None:
        await super().update(dataset, sparql)
        self.updated = self.armed

    async def query(self, dataset: str, sparql: str) -> Any:
        if self.updated and str(HAS_TARGET) in sparql:
            raise StoreUnavailable("down")
        return await super().query(dataset, sparql)


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    """The scene under a ``reviewer`` role that reads and annotates; pat is one, rita a reader, omar an outsider."""
    toy = ToyService(store=UnreadStore(), rules=commenting_rules())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await grant_role(scene, "pat", "reviewer")
        yield scene


async def comment(scene: Scene, who: str, iri: str, sent: CommentRequest = HELLO) -> Comment:
    """``comment_on`` as a surface without a route calls it: with no access and no class."""
    caller = VerifiedCaller(principal=principal_of(who), agent=None, global_roles=None)
    return await comment_on(scene.service.kit, caller, tenant_of(scene), iri, sent)


async def is_stored(scene: Scene, iri: str) -> bool:
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        return bool(await session.heads([iri]))


@pytest.mark.parametrize(
    ("who", "absent", "refusal"),
    [
        pytest.param("rita", False, Forbidden, id="may-read-only"),
        # the need is checked before the target is looked up, which would answer not found
        pytest.param("rita", True, Forbidden, id="may-read-only-nothing-there"),
        pytest.param("omar", False, NotFound, id="sees-nothing"),
        pytest.param("pat", True, NotFound, id="may-annotate-nothing-there"),
    ],
)
async def test_a_refused_comment_stores_nothing(
    scene: Scene, who: str, absent: bool, refusal: type[Exception]
) -> None:
    missing = f"{scene.book_iri.rsplit('/', 1)[0]}/00000000-0000-4000-8000-000000000001"
    before = len(scene.service.store.sent("update"))
    with pytest.raises(refusal):
        await comment(scene, who, missing if absent else scene.book_iri)
    assert len(scene.service.store.sent("update")) == before, "nothing was written"


@pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL writes comments and assignments",
    "a comment is the HTTP API's comment",
)
@pytest.mark.parametrize("audience", [None, ["librarian"]], ids=["everyone", "not-the-author"])
async def test_a_comment_is_stored_and_answered(scene: Scene, audience: list[str] | None) -> None:
    sent = CommentRequest(
        body_value="Cite this", comment_audience=audience, fields={"severity": "major"}
    )
    posted = await comment(scene, "pat", scene.book_iri, sent)
    kept = posted.model_dump(mode="json", exclude_none=True)
    assert (kept["body_value"], kept.get("comment_audience"), kept["severity"]) == (
        "Cite this",
        audience,
        "major",
    ), "the answer is the comment sent, listed for its author or not"
    assert await is_stored(scene, posted.id), "the comment answered is the one stored"


async def test_a_comment_takes_no_comment(scene: Scene) -> None:
    """No served class holds a comment, so REST has no thread at its address."""
    first = await comment(scene, "pat", scene.book_iri)
    before = len(scene.service.store.sent("update"))
    with pytest.raises(NotFound):
        await comment(scene, "pat", first.id)
    assert len(scene.service.store.sent("update")) == before, "nothing was written"


async def test_a_stored_comment_whose_thread_is_unread_says_so(scene: Scene) -> None:
    scene.service.store.armed = True
    with pytest.raises(CommentUnread) as unread:
        await comment(scene, "pat", scene.book_iri)
    assert unread.value.comment.body_value == HELLO.body_value, "it carries the comment as sent"
    assert isinstance(unread.value.__cause__, StoreUnavailable), "and is raised from the read's"
    assert await is_stored(scene, unread.value.comment.id), "the comment is stored"


ROUTES = pytest.mark.parametrize("by_target", [False, True], ids=["member", "target"])


async def by_rest(scene: Scene, *, by_target: bool) -> Any:
    url = (
        f"{scene.tenant}/rp-comments?target={scene.book_iri}"
        if by_target
        else f"{scene.book}/comments"
    )
    sent = HELLO.model_dump(mode="json", exclude_none=True)
    return await scene.http.post(url, json=sent, headers=scene.headers("pat"))


@MEMBER_THREAD
@TARGET_THREAD
@ROUTES
async def test_rest_answers_the_read_s_error_for_a_stored_comment(
    scene: Scene, by_target: bool
) -> None:
    scene.service.store.armed = True
    assert_problem(await by_rest(scene, by_target=by_target), 503, "unavailable")


@MEMBER_THREAD
@TARGET_THREAD
@ROUTES
async def test_rest_loads_the_caller_s_access_once(scene: Scene, by_target: bool) -> None:
    store, record = scene.service.store, str(scene.service.kit.iris.access(scene.tenant_iri))
    before = len(store.sent("query"))
    answer = await by_rest(scene, by_target=by_target)
    assert answer.status_code == 201, answer.text
    loads = [q for q in store.sent("query")[before:] if record in q]
    assert len(loads) == 1, "the shared call takes the access of the route's dependency"


async def assignees_by_rest(scene: Scene, verb: str, who: str = ADA, etag: str = "") -> Any:
    """The scene's book assigned to rita by ``PUT``, or taken (``POST``) or dropped (``DELETE``) by ``who``."""
    if verb == "PUT":
        return await assign(scene, who, [principal_of("rita")], etag or scene.book_etag)
    return await scene.http.request(
        verb, f"{scene.book}/assignees/self", headers=scene.headers(who)
    )


@pytest.mark.spec(
    "rp-service-api",
    "The router serves the assignees of an aggregate under an assignable workflow",
)
@pytest.mark.parametrize("verb", ["PUT", "POST", "DELETE"])
async def test_rest_answers_the_read_s_error_for_a_stored_change_of_assignees(
    scene: Scene, verb: str
) -> None:
    if verb == "DELETE":
        assert (await assignees_by_rest(scene, "POST")).status_code == 200, "ada has it to drop"
    async with unread_after_write(scene, StoreUnavailable("down")):
        assert_problem(await assignees_by_rest(scene, verb), 503, "unavailable")
    now = (await scene.http.get(scene.book, headers=scene.headers(ADA))).json()
    left = {"PUT": [principal_of("rita")], "POST": [principal_of(ADA)], "DELETE": []}[verb]
    assert now.get("assigned_to", []) == left, "the change is stored"
