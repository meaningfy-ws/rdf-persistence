"""The kit opens a caller's session with the caller's guard (enforcement-in-the-core D-6, task 2.4 a).

The world is the toy service's scene: ada, a librarian, has three books and a Prohibition of ``read``
on the first. ``kit.session`` is the system-reach call; ``caller_session`` and ``checked_session`` are
the caller's.
"""

import asyncio
from collections.abc import AsyncIterator

import pytest

from rdf_persistence import GrantSet, load_role_definitions
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    Grant,
    PolicyDocument,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.provenance.domain.generated.rp_provenance import Replace
from tests.events_follow import (
    FOLLOW_TIMEOUT,
    listening,
    mount,
    opening,
    reshape_grants,
    with_carol,
)
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import Scene, ban_reading
from tests.toy import ROLES
from tests.toy_service import DUNE_BODY, ToyService, principal_of

pytestmark = pytest.mark.spec("rp-access", "Access is checked below every surface")


async def another(scene: Scene, label: str) -> tuple[str, str, str]:
    """A book as ada: ``(IRI, path, ETag)``."""
    made = await scene.http.post(
        f"{scene.tenant}/books", json={**DUNE_BODY, "label": label}, headers=scene.headers("ada")
    )
    assert made.status_code == 201, made.text
    return made.json()["id"], made.headers["location"], made.headers["etag"]


async def put(scene: Scene, path: str, etag: str, label: str) -> str:
    """Replace a book as ada; its new ETag."""
    response = await scene.http.put(
        path,
        json={**DUNE_BODY, "label": label},
        headers=scene.headers("ada", **{"If-Match": etag}),
    )
    assert response.status_code == 200, response.text
    return response.headers["etag"]


@pytest.fixture
async def library(scene: Scene) -> tuple[Scene, VerifiedCaller, list[str]]:
    """The scene with b2 and b3 beside b1, and ada barred from reading b1: the scene, ada, ``[b2, b3]``."""
    b2, _, _ = await another(scene, "Two")
    b3, _, _ = await another(scene, "Three")
    await ban_reading(scene, scene.book_iri)
    return scene, VerifiedCaller(principal=principal_of("ada"), global_roles=None), sorted([b2, b3])


def tenant_id(scene: Scene) -> str:
    return scene.tenant_iri.rsplit("/", 1)[-1]


async def test_tc242_a_caller_session_finds_what_the_caller_may_read(library) -> None:
    scene, ada, readable = library
    async with scene.service.kit.caller_session(ada, tenant_id(scene)) as session:
        found = await session.find(Book)
    assert sorted(found) == readable, "b1 is hidden by the prohibition"


async def test_tc242_a_caller_session_refuses_the_read_of_the_hidden_book(library) -> None:
    scene, ada, _ = library
    async with scene.service.kit.caller_session(ada, tenant_id(scene)) as session:
        with pytest.raises(Forbidden):
            await session.get_graph(scene.book_iri)


def reaches_of(spans) -> list[str]:
    """The ``rp.access.reach`` values of the spans finished so far."""
    return [s.attributes["rp.access.reach"] for s in spans() if "rp.access.reach" in s.attributes]


async def test_tc245_the_listing_route_answers_what_the_caller_may_read(library, spans) -> None:
    scene, _, readable = library
    listed = await scene.http.get(f"{scene.tenant}/books", headers=scene.headers("ada"))
    assert listed.status_code == 200, listed.text
    assert sorted(item["id"] for item in listed.json()["items"]) == readable, "b2 and b3 only"
    assert "caller" in reaches_of(spans), "the route read through the caller's checked session"


@pytest.fixture
async def fast(service: ToyService) -> str:
    return mount(service, "/fast")


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        if not task.done():
            task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


async def test_tc246_the_replay_leaves_out_the_event_of_a_hidden_book(
    scene: Scene, fast: str, streams: set[asyncio.Task], spans
) -> None:
    kit = scene.service.kit
    await kit.relay.run_once()
    emma_iri, emma, emma_etag = await another(scene, "Emma")
    await reshape_grants(scene, with_carol(hide=scene.book_iri))
    await kit.relay.run_once()
    async with kit.relay.paused():  # three commits stay pending, in the order made
        one = await put(scene, scene.book, scene.book_etag, "One")
        await put(scene, scene.book, one, "Two")
        await put(scene, emma, emma_etag, "Emma 2")
        async with kit.session(scene.tenant_iri, kit.tenancy.toolkit.id) as session:
            made = [iri for iri, _ in await session.outbox.pending_activities()]
    await kit.relay.run_once()
    anchor, *after = made
    before = reaches_of(spans).count("caller")  # the puts above also ran in checked sessions
    carol = opening(streams, scene, "carol", events=1, **{"Last-Event-ID": anchor})
    await listening(kit.hub, scene.tenant_iri)
    opened = await asyncio.wait_for(carol, FOLLOW_TIMEOUT)
    entities = [
        [g.entity for g in Replace.model_validate_json(event.data).generations]
        for event in opened.events
    ]
    assert after, "commits came after the anchor"
    assert reaches_of(spans).count("caller") > before, (
        "the replay opened the caller's checked session"
    )
    assert entities == [[emma_iri]], (
        "the replay holds the visible book's event, not the hidden one's"
    )


def bot_header(scene: Scene) -> str:
    """The ``Authorization`` header of a token for ada that the agent ``bot`` acts on."""
    token = scene.service.signer.issue(sub="ada", extra={"act": {"sub": "bot"}})
    return f"Bearer {token}"


async def test_tc243_an_agent_that_may_only_annotate_comments_but_cannot_replace(scene) -> None:
    kit = scene.service.kit
    kit.policy = AccessPolicy.from_document(
        PolicyDocument(
            roles=load_role_definitions(ROLES),
            agents=[
                AgentCeiling(agent=principal_of("bot"), actions=[Action.READ, Action.ANNOTATE])
            ],
        )
    ).with_iris(kit.iris)

    def annotating(held: GrantSet) -> GrantSet:
        added = Grant(assignee=principal_of("ada"), target=scene.tenant_iri, action=Action.ANNOTATE)
        return GrantSet(grants=[*(held.grants or []), added])

    await reshape_grants(scene, annotating)
    checked = await kit.require_aggregate(
        bot_header(scene), tenant_id(scene), "books", scene.book_iri.rsplit("/", 1)[-1], Action.READ
    )
    async with kit.collaboration(checked) as collaboration:
        assert await collaboration.comment(scene.book_iri, "noted"), "the comment is stored"
        graph, _, version = await collaboration.session.get_graph(scene.book_iri)
        with pytest.raises(Forbidden):
            await collaboration.session.replace_graph(scene.book_iri, list(graph), version)


async def test_tc247_the_kit_session_is_system_reach(library, spans) -> None:
    scene, _, _ = library
    async with scene.service.kit.session(scene.tenant_iri, principal_of("ada")) as session:
        await session.get_graph(scene.book_iri)  # the hidden book: nothing is checked
    reaches = {
        s.attributes["rp.access.reach"] for s in spans() if "rp.access.reach" in s.attributes
    }
    assert reaches == {"system"}, "the span names the reach system"
    assert "no access is checked" in (ServiceKit.session.__doc__ or ""), "the docstring says so"
