"""The streams of a tenant send a comment to the followers its thread shows it to, over REST and GraphQL.

Every "nothing arrives" case ends with a change of the book, which must be the next thing to arrive.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from rdflib import RDF, Literal, URIRef

from rdf_persistence.api.entrypoints.activity_feed import part_shown
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.discussion.domain.generated.rp_discussion import PostComment, PostReply
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import OpenedStream
from tests.events_follow import follow, listening, opening, replace
from tests.relay_helpers import triples
from tests.scene import Scene, ban_reading, commenting_rules, grant_role
from tests.toy import ShelveBooks, toy_mapper
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.collaboration.collaboration_data import OA, RP, annotation

RULE = "The event stream follows a comment's audience"
COMMAND = "The event stream sends a command to its comment's audience"
HISTORY = "An aggregate's history follows a comment's audience"
pytestmark = pytest.mark.spec("rp-events", RULE)

FOLLOW = "subscription { activities { kind changed { id aggregate { __typename id } } } }"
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


async def with_the_book(scene: Scene, parent: str | None, *audience: str) -> set[str]:
    """One commit replaces the book and adds a comment, a reply to ``parent`` if given; what an answer
    that tells of the comment can hold: the command's name, its own slots and the comments."""
    kit, book, new = scene.service.kit, scene.book_iri, minted(scene)
    post = (
        PostReply(id=new_activity_id(), used_resource=book, replies_to=parent)
        if parent
        else PostComment(id=new_activity_id(), used_resource=book)
    )
    answers = [(URIRef(new), v.REPLIES_TO, URIRef(parent))] if parent else []
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(book)
        async with session.transaction(served=toy_mapper().served(post)) as transaction:
            version = await transaction.replace_graph(book, triples(book), version)
            await transaction.add_graph(new, [*said(scene, new, "one", *audience), *answers])
    scene.book_etag = f'"{version}"'
    return {type(post).__name__, "used_resource", "replies_to", new, *([parent] if parent else [])}


async def last_of_the_history(scene: Scene, surface: str, who: str) -> str:
    """The newest activity of the book's history, as ``surface`` gives it to ``who``."""
    headers = scene.headers(who)
    if surface == "rest":
        page = await scene.http.get(f"{scene.book}/history", headers=headers)
        return json.dumps(page.json()["items"][-1])
    query = f'{{ rpHistory(id: "{scene.book_iri}") {{ items {{ kind changed {{ id }} }} }} }}'
    page = await scene.http.post(
        f"{scene.tenant}/rp-graphql", json={"query": query}, headers=headers
    )
    return json.dumps(page.json()["data"]["rpHistory"]["items"][-1])


# the audience of the comment answered, none for no reply; that of the new one; who is told of it
WITH_THE_BOOK = pytest.mark.parametrize(
    ("answered", "audience", "told"),
    [
        (["librarian"], [], {ADA}),
        ([], ["librarian"], {ADA}),
        (None, ["librarian"], {ADA}),
        ([], [], {ADA, RITA}),
    ],
    ids=["a reply to a limited one", "a limited reply", "a limited comment", "a reply for all"],
)


@pytest.mark.spec("rp-events", COMMAND, "a comment saved with a book")
@SURFACES
@WITH_THE_BOOK
async def test_a_comment_stored_with_the_book_is_told_to_whom_its_thread_shows_it(
    scene: Scene,
    streams: set[asyncio.Task],
    surface: str,
    answered: list[str] | None,
    audience: list[str],
    told: set[str],
) -> None:
    parent = None if answered is None else await comment(scene, ADA, *answered)
    await scene.service.kit.relay.run_once()
    back = {"Last-Event-ID": await first_id(streams, scene)}
    live = {who: await following(streams, scene, surface, who, 2) for who in (ADA, RITA)}
    signs = await with_the_book(scene, parent, *audience)
    await scene.service.kit.relay.run_once()
    resumed = {who: await following(streams, scene, surface, who, 2, **back) for who in live}
    await replace(scene, scene.book, scene.book_etag, "After")
    for who, task in [*live.items(), *resumed.items()]:
        event = (await task).events[0]
        assert scene.book_iri in str(event.data), f"the book's change reaches {who}"
        found = {sign for sign in signs if sign in f"{event.event} {event.data}"}
        assert bool(found) == (who in told), f"{who} is sent {found}"


@pytest.mark.spec("rp-service-api", HISTORY, "a comment saved with a book")
@SURFACES
@WITH_THE_BOOK
async def test_the_history_tells_of_a_comment_whom_its_thread_shows_it(
    scene: Scene, surface: str, answered: list[str] | None, audience: list[str], told: set[str]
) -> None:
    parent = None if answered is None else await comment(scene, ADA, *answered)
    signs = await with_the_book(scene, parent, *audience)
    for who in (ADA, RITA):
        item = await last_of_the_history(scene, surface, who)
        assert scene.book_iri in item, f"the book's change is in the history {who} reads"
        found = {sign for sign in signs if sign in item}
        assert bool(found) == (who in told), f"{who} is given {found}"


async def shelved_with(scene: Scene, limited: str | None, **slots: str) -> None:
    """One commit of a command with ``slots`` replaces the book and changes the comment ``limited``, if given."""
    book, command = scene.book_iri, ShelveBooks(id=new_activity_id(), **slots)
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, of_book = await session.stored_graph(book)
        of_comment = (await session.stored_graph(limited))[2] if limited else ""
        async with session.transaction(served=toy_mapper().served(command)) as transaction:
            version = await transaction.replace_graph(book, triples(book), of_book)
            if limited:
                again = said(scene, limited, "again", "librarian")
                await transaction.replace_graph(limited, again, of_comment)
    scene.book_etag = f'"{version}"'


@pytest.mark.spec("rp-events", COMMAND, "a command that names a comment stored before")
@SURFACES
@pytest.mark.parametrize("slot", ["used_resource", "shelf_note"])
async def test_a_command_that_names_a_comment_stored_before_is_sent_to_whom_its_thread_shows_it(
    scene: Scene, streams: set[asyncio.Task], surface: str, slot: str
) -> None:
    limited = await comment(scene, ADA, "librarian")
    await scene.service.kit.relay.run_once()
    back = {"Last-Event-ID": await first_id(streams, scene)}
    # an event that used the comment is not sent, so the change that closes the case is the only one
    expected = {ADA: 2, RITA: 1 if slot == "used_resource" else 2}
    live = {who: await following(streams, scene, surface, who, n) for who, n in expected.items()}
    await shelved_with(scene, None, **{slot: limited})
    await scene.service.kit.relay.run_once()
    resumed = {
        who: await following(streams, scene, surface, who, n, **back) for who, n in expected.items()
    }
    await replace(scene, scene.book, scene.book_etag, "After")
    for following_now in (live, resumed):
        ends = set()
        for who, task in following_now.items():
            events = (await task).events
            told = " ".join(f"{event.event} {event.data}" for event in events)
            assert ("ShelveBooks" in told) == (who == ADA)
            assert limited not in told or who == ADA
            ends.add(events[-1].id)
        assert len(ends) == 1, "the change of the book that closes the case comes last"


@pytest.mark.spec("rp-events", COMMAND, "a command that names a record deleted since")
@pytest.mark.spec("rp-service-api", HISTORY, "a command that names a record deleted since")
@pytest.mark.parametrize("a_comment", [True, False])
async def test_a_command_that_names_a_record_deleted_since_is_told_whole_unless_it_was_a_comment(
    scene: Scene, streams: set[asyncio.Task], a_comment: bool
) -> None:
    kit = scene.service.kit
    a_book = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
    named = minted(scene) if a_comment else a_book
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        stored = said(scene, named, "one") if a_comment else triples(named)
        version = await session.add_graph(named, stored)
        await session.remove(named, version)
    await kit.relay.run_once()
    back = {"Last-Event-ID": await first_id(streams, scene)}
    await shelved_with(scene, None, shelf_note=named)
    await kit.relay.run_once()
    item = await last_of_the_history(scene, "rest", ADA)
    resumed = await following(streams, scene, "rest", ADA, 2, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    for told in (item, sent(await resumed)[0]):
        assert scene.book_iri in told, "the book's change is told"
        assert (named in told) == (not a_comment)


@pytest.mark.spec("rp-service-api", HISTORY, "a comment saved with a book")
@pytest.mark.spec("rp-service-api", HISTORY, "a command that names a comment stored before")
@pytest.mark.parametrize("changed", [True, False])
@pytest.mark.parametrize("slot", ["used_resource", "shelf_note", None])
async def test_the_history_gives_a_command_that_names_a_comment_to_whom_its_thread_shows_it(
    scene: Scene, slot: str | None, changed: bool
) -> None:
    limited = await comment(scene, ADA, "librarian")
    slots = {slot: limited} if slot else {"shelf_note": "top"}
    await shelved_with(scene, limited if changed else None, **slots)
    kinds = {}
    for who in (ADA, RITA):
        given = await last_of_the_history(scene, "rest", who)
        assert scene.book_iri in given, "the book's change is in the history"
        assert (limited in given) == (who == ADA and slot is not None)
        kinds[who] = json.loads(await last_of_the_history(scene, "graphql", who))["kind"]
    assert kinds == {ADA: "ShelveBooks", RITA: "Activity" if slot else "ShelveBooks"}


@pytest.mark.spec("rp-events", COMMAND, "a comment saved with a book")
@pytest.mark.parametrize("named", [True, False])
async def test_a_follower_is_sent_a_command_that_names_a_comment_its_thread_shows(
    scene: Scene, streams: set[asyncio.Task], named: bool
) -> None:
    limited = await comment(scene, ADA, "librarian")
    await scene.service.kit.relay.run_once()
    live = {who: await following(streams, scene, "rest", who, 1) for who in (ADA, RITA)}
    await shelved_with(scene, limited, shelf_note=limited if named else "top")
    await scene.service.kit.relay.run_once()
    for who, task in live.items():
        (event,) = (await task).events
        assert scene.book_iri in str(event.data), f"the book's change reaches {who}"
        assert (limited in str(event.data)) == (who == ADA)
        assert (event.event == "ShelveBooks") == (who == ADA or not named)


@pytest.mark.spec("rp-events", COMMAND)
@pytest.mark.spec("rp-service-api", HISTORY)
async def test_a_comment_the_caller_is_prohibited_to_read_is_not_told_of(
    scene: Scene, streams: set[asyncio.Task]
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    signs = await with_the_book(scene, None)
    (new,) = await thread(scene, ADA)
    await ban_reading(scene, new)
    await scene.service.kit.relay.run_once()
    item = await last_of_the_history(scene, "rest", ADA)
    resumed = await following(streams, scene, "rest", ADA, 2, **back)
    await replace(scene, scene.book, scene.book_etag, "After")
    event = (await resumed).events[0]
    for told in (item, f"{event.event} {event.data}"):
        assert scene.book_iri in told, "the book's change is told"
        assert not {sign for sign in signs if sign in told}


@pytest.mark.spec("rp-events", COMMAND, "a comment saved with a book, then deleted")
@pytest.mark.spec("rp-service-api", HISTORY, "a comment saved with a book, then deleted")
async def test_a_comment_deleted_since_is_told_to_nobody_by_the_history_and_a_resumed_stream(
    scene: Scene, streams: set[asyncio.Task]
) -> None:
    back = {"Last-Event-ID": await first_id(streams, scene)}
    parent = await comment(scene, ADA)
    signs = await with_the_book(scene, parent)
    (new,) = await thread(scene, ADA) - {parent}
    async with scene.service.kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(new)
        await session.remove(new, version)
    await scene.service.kit.relay.run_once()
    for who in (ADA, RITA):
        given = json.loads(await last_of_the_history(scene, "graphql", who))
        assert given["kind"] == "Activity"
        item = await last_of_the_history(scene, "rest", who)
        # the post of the parent, then the book's change
        event = (await (await following(streams, scene, "rest", who, 2, **back))).events[1]
        for told in (item, f"{event.event} {event.data}"):
            assert scene.book_iri in told, f"the book's change is told to {who}"
            assert not {sign for sign in signs if sign in told}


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


@SURFACES
async def test_the_comment_of_an_event_is_read_once_for_a_follower(
    scene: Scene, streams: set[asyncio.Task], surface: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    live = await following(streams, scene, surface, RITA, 1)
    posted = await comment(scene, ADA)
    store, asked = scene.service.store, []
    query = store.query

    async def counted(dataset: str, text: str) -> Any:
        asked.append(text)
        return await query(dataset, text)

    monkeypatch.setattr(store, "query", counted)
    await scene.service.kit.relay.run_once()
    (data,) = sent(await live)
    assert posted in data
    assert len([text for text in asked if graph_iri(posted) in text]) == 1


@pytest.mark.spec("rp-service-api", HISTORY, "a command that names a comment stored before")
@pytest.mark.parametrize("still_stored", [True, False])
async def test_a_reply_is_told_as_a_plain_activity_when_only_its_parent_is_not_shown(
    scene: Scene, still_stored: bool
) -> None:
    """The commit stores no reply of its own, so the parent is the only comment it tells of."""
    kit = scene.service.kit
    parent = await comment(scene, ADA, "librarian")
    reply = PostReply(id=new_activity_id(), used_resource=scene.book_iri, replies_to=parent)
    async with kit.session(scene.tenant_iri, principal_of(ADA)) as session:
        _, _, version = await session.stored_graph(scene.book_iri)
        async with session.transaction(served=toy_mapper().served(reply)) as transaction:
            await transaction.replace_graph(scene.book_iri, triples(scene.book_iri), version)
        if not still_stored:
            await session.remove(parent, (await session.stored_graph(parent))[2])
    item = await last_of_the_history(scene, "rest", RITA)
    assert scene.book_iri in item, "the book's change is told"
    assert parent not in item
    assert "replies_to" not in item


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
