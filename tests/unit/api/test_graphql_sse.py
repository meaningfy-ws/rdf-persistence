"""The GraphQL route over server-sent events: what it answers, and how a subscription ends (graphql-read-write D-14).

The stream is read with the testkit's ``open_event_stream``, which only sends a ``GET``:
``tests.events_follow.posting`` turns that request into the ``POST`` of a GraphQL document.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import APIRouter

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    SseSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_routes import add_graphql_route
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity, Add, Generation
from rdf_persistence.testkit import OpenedStream, open_event_stream, wait_until_async
from tests.events_follow import (
    FOLLOW_TIMEOUT,
    TIMEOUT,
    drained,
    events_of,
    listening,
    posting,
    replace,
    reshape_grants,
)
from tests.scene import Scene, problem_of
from tests.toy import graph_of
from tests.toy_service import ADA, DUNE_BODY, OMAR, RITA, ToyService, principal_of

FOLLOWS = "A client follows a tenant's changes over GraphQL"
pytestmark = pytest.mark.spec("rp-graphql-surface", FOLLOWS)

SIZE = "GraphQL bounds the size of an answer"
MAX = 1000
LONG = "x" * 2 * MAX

SSE = "text/event-stream"
FOLLOW = "subscription { activities { changed { id aggregate { ... on Book { label } } } } }"
NEVER_STORED = "urn:uuid:00000000-0000-0000-0000-000000000000"


@asynccontextmanager
async def library(
    *,
    graphql: dict[str, Any] | None = None,
    sse: dict[str, float] | None = None,
    events: dict[str, int] | None = None,
) -> AsyncIterator[Scene]:
    """The scene on a toy with GraphQL on, everything it committed already relayed."""
    settings = ToolkitSettings(
        graphql=GraphqlSettings(enabled=True, **(graphql or {})),
        sse=SseSettings(**(sse or {})),
        events=EventSettings(**(events or {})),
    )
    toy = ToyService(toolkit=settings)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        yield scene


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    """The streams a test opened; one left pending is cancelled and awaited at teardown."""
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


def opening(
    streams: set[asyncio.Task],
    scene: Scene,
    query: str = FOLLOW,
    *,
    who: str = ADA,
    events: int = 5,  # more than comes, unless a test says so: it returns when the stream ends
    chunks: list[bytes] | None = None,
    prefix: str = "",
    **given: Any,
) -> "asyncio.Task[OpenedStream]":
    """Post ``query`` as ``who`` and read the events; ``given`` is ``variables``, ``operationName`` and headers."""
    body = {"query": query} | {
        key: given.pop(key) for key in ("variables", "operationName") if key in given
    }
    headers = {"Accept": SSE, "Content-Type": "application/json", **given}
    task = asyncio.ensure_future(
        open_event_stream(
            posting(scene.service.app, json.dumps(body).encode(), [] if chunks is None else chunks),
            f"{prefix}{scene.tenant}/rp-graphql",
            headers={**scene.headers(who), **headers},
            events=events,
            timeout=FOLLOW_TIMEOUT,
        )
    )
    streams.add(task)
    return task


async def post(scene: Scene, query: str, who: str = ADA, **headers: str) -> Any:
    return await scene.http.post(
        f"{scene.tenant}/rp-graphql",
        json={"query": query},
        headers=scene.headers(who, **headers),
    )


def named(opened: OpenedStream) -> list[str | None]:
    return [event.event for event in opened.events]


def bodies(opened: OpenedStream) -> list[Any]:
    """The JSON of each ``next``."""
    return [json.loads(event.data or "") for event in opened.events if event.event == "next"]


def labels(body: Any) -> list[str | None]:
    changed = body["data"]["activities"]["changed"]
    return [(change["aggregate"] or {}).get("label") for change in changed]


async def following(scene: Scene, n: int = 1) -> None:
    await listening(scene.service.kit.hub, scene.tenant_iri, n)


def handmade(scene: Scene, entity: str, iri: str) -> Activity:
    """An ``Add`` of the book ``entity``, offered to the hub without a commit."""
    part = Generation(
        activity=iri,
        at_time=datetime.now(UTC),
        entity=entity,
        entity_version="v",
        entity_class=scene.service.kit.view.get_uri("Book", expand=True),
    )
    return Add(id=iri, generations=[part])


def without_rita(held: GrantSet) -> GrantSet:
    keep = [g for g in held.grants or [] if g.assignee != principal_of(RITA)]
    return GrantSet(grants=keep, prohibitions=held.prohibitions)


# 3.4: the answer over SSE


@pytest.mark.parametrize("accept", [SSE, f"application/graphql-response+json, {SSE}"])
async def test_a_query_is_one_next_and_one_complete(
    accept: str, streams: set[asyncio.Task]
) -> None:
    async with library() as scene:
        query = f'{{ book(id: "{scene.book_iri}") {{ label }} }}'
        opened = await opening(streams, scene, query, Accept=accept)
        assert named(opened) == ["next", "complete"], opened
        assert bodies(opened) == [(await post(scene, query)).json()], "the JSON answer's body"


@pytest.mark.parametrize("accept", [f"application/json, {SSE}", f"{SSE};q=0.5, application/json"])
async def test_a_query_that_accepts_both_is_answered_as_json(accept: str) -> None:
    async with library() as scene:
        query = f'{{ book(id: "{scene.book_iri}") {{ label }} }}'
        response = await post(scene, query, Accept=accept)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].split(";")[0] == "application/json"  # D-57
        assert response.json() == {"data": {"book": {"label": "Dune"}}}


async def test_a_mutation_is_executed_once_and_answered_as_events(
    streams: set[asyncio.Task],
) -> None:
    async with library(graphql={"allow_writes": True}) as scene:
        opened = await opening(
            streams,
            scene,
            "mutation($i: BookInput!) { createBook(input: $i) { label } }",
            variables={"i": {**DUNE_BODY, "label": "Emma", "chapters": [{"number": 1}]}},
        )
        assert named(opened) == ["next", "complete"], opened
        assert bodies(opened) == [{"data": {"createBook": {"label": "Emma"}}}]
        page = await post(scene, "{ bookPage { total } }")
        assert page.json()["data"]["bookPage"]["total"] == 2, "the scene's book and one more"


@pytest.mark.spec("rp-graphql-surface", SIZE)
async def test_a_mutation_with_too_large_an_answer_is_answered_as_applied(
    streams: set[asyncio.Task],
) -> None:
    async with library(graphql={"allow_writes": True, "max_result_bytes": MAX}) as scene:
        opened = await opening(
            streams,
            scene,
            "mutation($i: BookInput!) { createBook(input: $i) { id label } }",
            variables={"i": {**DUNE_BODY, "label": LONG, "chapters": [{"number": 1}]}},
        )
        assert named(opened) == ["next", "complete"], opened
        (body,) = bodies(opened)
        (error,) = body["errors"]
        left = error["extensions"]["applied"]
        assert body["data"] == {"createBook": {"id": left["id"], "label": None}}


@pytest.mark.spec("rp-graphql-surface", FOLLOWS, "a subscription without server-sent events")
@pytest.mark.parametrize(
    "accept", [None, "application/json", "*/*", f"{SSE};q=0", f"{SSE};q=0, */*"]
)
async def test_a_subscription_without_server_sent_events_is_not_acceptable(
    accept: str | None,
) -> None:
    async with library() as scene:
        response = await post(scene, FOLLOW, **({} if accept is None else {"Accept": accept}))
        problem = problem_of(response)
        assert (response.status_code, problem.type.rsplit("/", 1)[-1]) == (406, "not-acceptable")
        assert scene.service.kit.hub.followers(scene.tenant_iri) == 0, "nothing runs"


@pytest.mark.parametrize(
    "accept", [f"application/json, {SSE}", f"application/json, {SSE};q=0.1", "Text/Event-Stream"]
)
async def test_a_subscription_that_names_server_sent_events_is_streamed(
    accept: str, streams: set[asyncio.Task]
) -> None:
    async with library() as scene:
        opened = await opening(streams, scene, events=0, Accept=accept)
        assert (opened.status, opened.headers["content-type"].split(";")[0]) == (200, SSE)


@pytest.mark.parametrize("variables", [None, {"shown": "x"}], ids=["missing", "wrong-type"])
async def test_a_faulty_variable_refuses_a_subscription_before_it_follows(
    variables: dict[str, str] | None, streams: set[asyncio.Task]
) -> None:
    async with library() as scene:
        query = "query($shown: Boolean!) { __typename @include(if: $shown) }"
        asked = await scene.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": query, "variables": variables},
            headers=scene.headers(ADA),
        )
        subscription = "subscription($shown: Boolean!) { activities { id @include(if: $shown) } }"
        opened = await opening(streams, scene, subscription, variables=variables)
        assert named(opened) == ["next", "complete"], opened
        (body,) = bodies(opened)
        said = [error["message"] for error in body["errors"]]
        assert said == [error["message"] for error in asked.json()["errors"]], "as a query's"
        assert scene.service.kit.hub.followers(scene.tenant_iri) == 0, "nothing followed"


@pytest.mark.parametrize(
    "query",
    [
        "subscription {",
        "subscription { activities { nothing } }",
        "subscription A { activities { id } } subscription B { activities { id } }",
        "subscription { a: activities { id } b: activities { id } }",
        "subscription { activities { changed { aggregate { ... on Book {"
        " written_by { label } } } } } }",
    ],
    ids=["syntax", "validation", "unknown-operation", "two-root-fields", "too-deep"],
)
async def test_a_refused_document_is_a_next_with_errors_and_a_complete(
    query: str, streams: set[asyncio.Task]
) -> None:
    async with library(graphql={"max_depth": 4}) as scene:
        opened = await opening(streams, scene, query)
        assert named(opened) == ["next", "complete"], opened
        (body,) = bodies(opened)
        assert body == (await post(scene, query)).json(), "what JSON answers"
        assert body["errors"], "refused"


@pytest.mark.spec("rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API")
async def test_a_right_on_one_book_alone_cannot_subscribe_as_it_cannot_follow_rp_events() -> None:
    async with library() as scene:
        ada = Grant(assignee=principal_of(ADA), target=scene.tenant_iri, role="librarian")
        book = Grant(
            assignee=principal_of("mia"), target=graph_of(scene.book_iri), action=Action.READ
        )
        await scene.set_grants(GrantSet(grants=[ada, book]))
        response = await post(scene, FOLLOW, "mia", Accept=SSE)
        events = await scene.http.get(events_of(scene, ""), headers=scene.headers("mia"))
        ours, theirs = problem_of(response), problem_of(events)
        assert response.status_code == events.status_code != 200, response.text
        assert (ours.type, ours.title, ours.detail) == (theirs.type, theirs.title, theirs.detail)


async def test_a_hidden_tenant_is_not_found_before_the_document_is_read() -> None:
    async with library() as scene:
        response = await post(scene, "subscription {", OMAR, Accept=SSE)
        assert response.status_code == 404, response.text


async def test_the_headers_are_those_of_rp_events(streams: set[asyncio.Task]) -> None:
    async with library() as scene:
        events = await open_event_stream(
            scene.service.app, events_of(scene, ""), headers=scene.headers(ADA)
        )
        opened = await opening(streams, scene, events=0)
        assert (opened.status, opened.headers) == (200, events.headers)


async def test_silence_sends_the_keep_alive_comment(streams: set[asyncio.Task]) -> None:
    async with library(sse={"keep_alive_seconds": 0.001}) as scene:
        chunks: list[bytes] = []
        stream = opening(streams, scene, events=1, chunks=chunks)

        async def commented() -> bool:
            return b": keep-alive\n\n" in chunks

        await wait_until_async(commented, "a comment", timeout=TIMEOUT, poll_seconds=0.001)
        await replace(scene, scene.book, scene.book_etag, "Dune Messiah")
        assert named(await stream) == ["next"]


# 3.5: how a stream ends and resumes


@pytest.mark.spec("rp-graphql-surface", FOLLOWS, "a client comes back")
async def test_each_next_has_the_activity_as_id_and_a_resume_gets_what_was_missed_once(
    streams: set[asyncio.Task],
) -> None:
    async with library() as scene:
        listener = opening(streams, scene, events=2)
        await following(scene)
        etag = await replace(scene, scene.book, scene.book_etag, "One")
        etag = await replace(scene, scene.book, etag, "Two")
        first, second = [event.id for event in (await listener).events]
        assert first != second, "one IRI for each activity"
        assert scene.service.kit.iris.is_activity(scene.tenant_iri, first or ""), first
        again = opening(streams, scene, events=2, **{"Last-Event-ID": first})
        await following(scene)
        await replace(scene, scene.book, etag, "Three")
        missed, live = (await again).events
        assert missed.id == second, "what was missed"
        assert live.id not in (first, second), "then what came after, none twice"


async def test_an_unknown_last_event_id_sends_a_reset_and_the_stream_goes_on(
    streams: set[asyncio.Task],
) -> None:
    async with library() as scene:
        stream = opening(streams, scene, events=2, **{"Last-Event-ID": NEVER_STORED})
        await following(scene)
        await replace(scene, scene.book, scene.book_etag, "Live")
        opened = await stream
        reset, live = bodies(opened)
        assert reset == {"data": None, "extensions": {"reset": True}}
        assert opened.events[0].id is None, "a reset anchors no resume"
        assert labels(live) == ["Live"]


async def test_the_lifetime_closes_the_stream_without_complete(
    streams: set[asyncio.Task],
) -> None:
    async with library() as scene:
        now = [datetime.now(UTC)]
        router = APIRouter()
        add_graphql_route(router, scene.service.kit, clock=lambda: now[0])
        scene.service.app.include_router(router, prefix="/clocked")
        stream = opening(streams, scene, prefix="/clocked")
        await following(scene)
        etag = await replace(scene, scene.book, scene.book_etag, "In time")
        await drained(scene.service.kit.hub, scene.tenant_iri)
        now[0] += timedelta(minutes=6)
        await replace(scene, scene.book, etag, "Too late")
        assert named(await stream) == ["next"], "closed, not completed"


async def test_a_full_queue_closes_the_stream_without_complete(
    streams: set[asyncio.Task],
) -> None:
    async with library(events={"hub_queue_size": 2}) as scene:
        stream = opening(streams, scene)
        await following(scene)
        for n in range(3):  # in a row: the stream has not read
            activity = handmade(scene, scene.book_iri, f"urn:uuid:a{n}")
            scene.service.kit.hub.offer(scene.tenant_iri, activity)
        assert (await stream).events == []


@pytest.mark.spec("rp-graphql-surface", FOLLOWS, "access lost while subscribed")
@pytest.mark.parametrize(
    "ttl", [0.001, 3600], ids=["found-by-the-stream", "found-by-a-message-s-read"]
)
async def test_lost_access_is_one_next_with_the_problem_and_a_complete(
    ttl: float, streams: set[asyncio.Task]
) -> None:
    async with library(sse={"access_ttl_seconds": ttl, "keep_alive_seconds": 0.05}) as scene:
        stream = opening(streams, scene, who=RITA)
        await following(scene)
        await reshape_grants(scene, without_rita)
        await replace(scene, scene.book, scene.book_etag, "Not for rita")
        opened = await stream
        assert named(opened) == ["next", "complete"], opened
        (body,) = bodies(opened)
        (error,) = body["errors"]
        assert error["extensions"]["problem"]["status"] == 404, "the tenant is hidden from her now"
        assert "data" not in body, "no message names the book"


async def test_an_unexpected_error_is_the_internal_error_without_its_text(
    streams: set[asyncio.Task], monkeypatch: pytest.MonkeyPatch
) -> None:
    async with library() as scene:

        def broken(*_: Any) -> Any:
            raise RuntimeError("secret")

        stream = opening(streams, scene)
        await following(scene)
        monkeypatch.setattr(scene.service.kit, "checked_session", broken)  # X2
        await replace(scene, scene.book, scene.book_etag, "Boom")
        opened = await stream
        assert named(opened) == ["next"], "closed, not completed: the client comes back"
        (error,) = bodies(opened)[0]["errors"]
        assert error["message"] == "Internal error"
        assert error["extensions"]["problem"]["status"] == 500
        assert "secret" not in (opened.events[0].data or "")


@pytest.mark.parametrize("ending", ["lost-access", "unexpected-error"])
@pytest.mark.parametrize(
    ("query", "given"),
    [
        ("subscription { mine: activities { id } }", {}),
        ("subscription { ...F } fragment F on Subscription { mine: activities { id } }", {}),
        (
            "subscription A { a: activities { id } } subscription B { mine: activities { id } }",
            {"operationName": "B"},
        ),
    ],
    ids=["alias", "alias-in-a-fragment", "second-operation"],
)
async def test_the_error_that_ends_a_stream_has_the_client_s_alias_as_its_path(
    query: str,
    given: dict[str, str],
    ending: str,
    streams: set[asyncio.Task],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library(sse={"access_ttl_seconds": 0.001, "keep_alive_seconds": 0.05}) as scene:

        def broken(*_: Any) -> Any:
            raise RuntimeError("secret")

        stream = opening(streams, scene, query, who=RITA, **given)
        await following(scene)
        if ending == "lost-access":
            await reshape_grants(scene, without_rita)
        else:
            monkeypatch.setattr(scene.service.kit, "checked_session", broken)  # X2
        await replace(scene, scene.book, scene.book_etag, "Dune Messiah")
        (error,) = bodies(await stream)[0]["errors"]
        status = error["extensions"]["problem"]["status"]
        assert (error["path"], status) == (["mine"], 404 if ending == "lost-access" else 500)


async def test_a_selection_s_error_is_that_message_s_and_the_stream_goes_on(
    streams: set[asyncio.Task],
) -> None:
    async with library() as scene:
        kit = scene.service.kit
        stream = opening(streams, scene, events=2)
        await following(scene)
        gone = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
        kit.hub.offer(scene.tenant_iri, handmade(scene, gone, "urn:uuid:gone"))
        kit.hub.offer(scene.tenant_iri, handmade(scene, scene.book_iri, "urn:uuid:here"))
        refused, served = bodies(await stream)
        assert refused["errors"][0]["extensions"]["problem"]["status"] == 404, refused
        assert (labels(served), "errors" in served) == (["Dune"], False)


@pytest.mark.spec("rp-graphql-surface", SIZE, "a change too large for a message")
async def test_a_message_over_the_size_carries_the_problem_and_the_stream_goes_on(
    streams: set[asyncio.Task],
) -> None:
    async with library(graphql={"max_result_bytes": MAX}) as scene:
        query = "subscription { a: activities { changed { aggregate { ... on Book { label } } } } }"
        stream = opening(streams, scene, query, events=2)
        await following(scene)
        etag = await replace(scene, scene.book, scene.book_etag, LONG)
        await replace(scene, scene.book, etag, "Short")
        opened = await stream
        assert named(opened) == ["next", "next"], opened
        large, short = bodies(opened)
        assert large["data"] == {"a": None}
        (error,) = large["errors"]
        problem = error["extensions"]["problem"]
        assert (error["path"], problem["type"].rsplit("/", 1)[1]) == (["a"], "bad-query")
        assert problem["detail"] == f"the answer passed {MAX} bytes"
        first = opened.events[0].id or ""
        assert scene.service.kit.iris.is_activity(scene.tenant_iri, first), "to resume after it"
        assert "errors" not in short, short
        assert short["data"]["a"]["changed"][0]["aggregate"] == {"label": "Short"}


async def test_a_client_that_leaves_while_a_message_is_made_leaves_nothing_open(
    streams: set[asyncio.Task], monkeypatch: pytest.MonkeyPatch
) -> None:
    async with library() as scene:
        inside, closed = asyncio.Event(), asyncio.Event()

        @asynccontextmanager
        async def held(*_: Any) -> AsyncIterator[None]:
            try:
                inside.set()
                await asyncio.Event().wait()
                yield
            finally:
                closed.set()

        stream = opening(streams, scene)
        await following(scene)
        monkeypatch.setattr(scene.service.kit, "checked_session", held)  # X2
        await replace(scene, scene.book, scene.book_etag, "Held")
        await asyncio.wait_for(inside.wait(), TIMEOUT)
        stream.cancel()
        await asyncio.gather(stream, return_exceptions=True)
        assert closed.is_set(), "the message's session is closed"
        assert scene.service.kit.hub.followers(scene.tenant_iri) == 0, "and the feed"
