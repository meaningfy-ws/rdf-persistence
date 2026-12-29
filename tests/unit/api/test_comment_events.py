"""The streams of a tenant send a comment to the followers its thread shows it to, over REST and GraphQL.

Every "nothing arrives" case ends with a change of the book, which must be the next thing to arrive.
"""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest
from rdflib import RDF, Literal, URIRef

from rdf_persistence.api.entrypoints.activity_feed import part_shown
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.discussion.services.comment_visibility import comment_iris
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import OpenedStream
from tests.events_follow import follow, listening, opening, replace
from tests.scene import Scene, commenting_rules, grant_role
from tests.toy_service import ADA, RITA, ToyService
from tests.unit.collaboration.collaboration_data import OA, RP, annotation

RULE = "The event stream follows a comment's audience"
pytestmark = pytest.mark.spec("rp-events", RULE)

FOLLOW = "subscription { activities { changed { id aggregate { __typename id } } } }"
PAT = "pat"  # a reviewer: reads and annotates
SURFACES = pytest.mark.parametrize("surface", ["rest", "graphql"])


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    settings = ToolkitSettings(graphql=GraphqlSettings(enabled=True))
    toy = ToyService(rules=commenting_rules(), toolkit=settings)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        made = await Scene.set_up(toy, http)
        await grant_role(made, PAT, "reviewer")
        await toy.kit.relay.run_once()
        yield made


async def following(
    streams: set[asyncio.Task], scene: Scene, surface: str, who: str, events: int, **headers: str
) -> "asyncio.Task[OpenedStream]":
    """``who`` follows the tenant over ``surface`` until ``events`` came."""
    if surface == "graphql":
        return await follow(streams, scene, FOLLOW, who=who, events=events, **headers)
    hub = scene.service.kit.hub
    before = hub.followers(scene.tenant_iri)
    task = opening(streams, scene, who, prefix="", events=events, **headers)
    await listening(hub, scene.tenant_iri, before + 1)
    return task


def sent(opened: OpenedStream) -> list[str]:
    return [event.data or "" for event in opened.events]


async def comment(scene: Scene, who: str, *audience: str, reply_to: str | None = None) -> str:
    body: dict[str, Any] = {"body_value": "noted", "comment_audience": list(audience)}
    if reply_to:
        body["replies_to"] = reply_to
    done = await scene.http.post(f"{scene.book}/comments", json=body, headers=scene.headers(who))
    assert done.status_code == 201, done.text
    return done.json()["id"]


async def thread(scene: Scene, who: str) -> set[str]:
    page = await scene.http.get(f"{scene.book}/comments", headers=scene.headers(who))
    return {c["id"] for c in page.json()["comments"]}


def minted(scene: Scene) -> str:
    return str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "comment", "comments"))


def said(scene: Scene, iri: str, text: str, *audience: str) -> list:
    """The triples of a comment on the scene's book, as the toolkit stores them."""
    return annotation(
        iri,
        (v.HAS_TARGET, URIRef(scene.book_iri)),
        (OA.bodyValue, Literal(text)),
        (OA.motivatedBy, OA.commenting),
        *((RP.audience, Literal(role)) for role in audience),
    )


async def first_id(streams: set[asyncio.Task], scene: Scene) -> str:
    """The id of a change of the book, to resume from; the scene keeps the book's new ETag."""
    task = await following(streams, scene, "rest", ADA, 1)
    scene.book_etag = await replace(scene, scene.book, scene.book_etag, "Before")
    return str((await task).events[0].id)


@pytest.mark.spec("rp-events", RULE, "each follower and its thread")
@SURFACES
async def test_each_follower_is_sent_the_comments_its_thread_shows(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    # what each follower's thread will show, and the change of the book that closes the case
    expected = {ADA: 5, RITA: 3, PAT: 2}
    live = {
        who: await following(streams, scene, surface, who, n + 1) for who, n in expected.items()
    }
    everyone = await comment(scene, PAT)
    secret = await comment(scene, PAT, "librarian")  # its own author is outside its audience
    readers = await comment(scene, ADA, "reader", "librarian")
    below = await comment(scene, ADA, reply_to=secret)
    answer = await comment(scene, ADA, reply_to=everyone)
    posted = {everyone, secret, readers, below, answer}
    await scene.service.kit.relay.run_once()
    resumed = {
        who: await following(streams, scene, surface, who, n + 1, **back)
        for who, n in expected.items()
    }
    await replace(scene, scene.book, scene.book_etag, "After")
    for who, count in expected.items():
        shown = await thread(scene, who)
        assert len(shown) == count, f"the premise: the thread of {who}"
        for opened in (await live[who], await resumed[who]):
            *comments, last = sent(opened)
            assert {c for c in posted for data in comments if c in data} == shown, who
            assert not [c for c in posted if c in last], f"the book's change comes last for {who}"


@pytest.mark.spec("rp-events", RULE, "a comment among other parts")
@SURFACES
async def test_a_hidden_comment_leaves_the_rest_of_an_event(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    live = await following(streams, scene, surface, RITA, 2)
    hidden, shown = minted(scene), minted(scene)
    async with (
        scene.service.kit.session(scene.tenant_iri, ADA) as session,
        session.transaction() as transaction,
    ):
        await transaction.add_graph(hidden, said(scene, hidden, "one", "librarian"))
        await transaction.add_graph(shown, said(scene, shown, "two"))
    await scene.service.kit.relay.run_once()
    resumed = await following(streams, scene, surface, RITA, 2, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    for task in (live, resumed):
        data, last = sent(await task)
        assert shown in data, "the comment for everyone"
        assert hidden not in data + last


@pytest.mark.spec("rp-events", RULE, "a comment changed and deleted")
@SURFACES
async def test_a_hidden_comment_changed_or_deleted_is_not_sent(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    hidden = await comment(scene, ADA, "librarian")
    await scene.service.kit.relay.run_once()
    back = {"Last-Event-ID": await first_id(streams, scene)}
    live = await following(streams, scene, surface, RITA, 1)
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        _, _, version = await session.stored_graph(hidden)
        version = await session.replace_graph(
            hidden, said(scene, hidden, "again", "librarian"), version
        )
        await session.remove(hidden, version)
    await scene.service.kit.relay.run_once()
    resumed = await following(streams, scene, surface, RITA, 1, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    for task in (live, resumed):
        (data,) = sent(await task)
        assert scene.book_iri in data, "the book's change is the first thing sent"
        assert hidden not in data


@SURFACES
async def test_a_comment_for_everyone_is_sent_when_changed_and_not_when_deleted(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    shown = await comment(scene, ADA)
    await scene.service.kit.relay.run_once()
    back = {"Last-Event-ID": await first_id(streams, scene)}
    changed = await following(streams, scene, surface, RITA, 1)
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        _, _, version = await session.stored_graph(shown)
        version = await session.replace_graph(shown, said(scene, shown, "removed"), version)
        await scene.service.kit.relay.run_once()
        (data,) = sent(await changed)
        assert shown in data, "the changed text is told of"
        live = await following(streams, scene, surface, RITA, 1)
        await session.remove(shown, version)
    await scene.service.kit.relay.run_once()
    resumed = await following(streams, scene, surface, RITA, 1, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    for task in (live, resumed):
        (data,) = sent(await task)
        assert scene.book_iri in data, "the book's change is the first thing sent"
        assert shown not in data


@SURFACES
async def test_a_comment_with_a_second_type_follows_its_audience(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    live = await following(streams, scene, surface, RITA, 1)
    hidden = minted(scene)
    first = URIRef("http://a.example/Note")  # sorts before the IRI of a web annotation
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        await session.add_graph(
            hidden,
            [*said(scene, hidden, "one", "librarian"), (URIRef(hidden), RDF.type, first)],
        )
    await scene.service.kit.relay.run_once()
    resumed = await following(streams, scene, surface, RITA, 1, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    for task in (live, resumed):
        (data,) = sent(await task)
        assert scene.book_iri in data, "the book's change is the first thing sent"
        assert hidden not in data


@SURFACES
async def test_an_annotation_the_application_wrote_is_sent_as_any_aggregate(
    scene: Scene, streams: set[asyncio.Task], surface: str
) -> None:
    live = await following(streams, scene, surface, RITA, 1)
    limited, own = minted(scene), minted(scene)
    target = (v.HAS_TARGET, URIRef(scene.book_iri))
    async with scene.service.kit.session(scene.tenant_iri, ADA) as session:
        # no text, so neither is a comment; the first still names an audience
        await session.add_graph(
            limited, annotation(limited, target, (RP.audience, Literal("librarian")))
        )
        await session.add_graph(own, annotation(own, target))
    await scene.service.kit.relay.run_once()
    (data,) = sent(await live)
    assert own in data
    assert limited not in data


async def test_an_event_without_a_comment_asks_the_store_nothing(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers(RITA)["Authorization"])
    access = await kit.gate.check(caller, scene.tenant_iri, scene.tenant_iri, "read")
    offered: list[Activity] = []
    async with kit.hub.subscribe(scene.tenant_iri) as queue:
        await replace(scene, scene.book, scene.book_etag, "After")
        offered.append(queue.get_nowait())

    async def refused(*_: Any) -> Any:
        raise AssertionError("a query for an event that names no comment")

    monkeypatch.setattr(scene.service.store, "query", refused)
    assert await part_shown(kit, caller, access, offered[0]) == offered[0]


def test_an_application_s_own_class_named_comment_is_no_comment(scene: Scene) -> None:
    class Own:
        """What ``GeneratedModels`` answers for an application that declares its own ``Comment``."""

        def named(self, name: str) -> type:
            return Activity

    kit = scene.service.kit
    assert comment_iris(kit.view, Own()) == frozenset()
    assert str(v.ANNOTATION) in comment_iris(kit.view, kit.models)
