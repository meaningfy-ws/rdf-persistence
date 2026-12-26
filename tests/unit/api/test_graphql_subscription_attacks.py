"""Attacks on the GraphQL subscription (graphql-read-write 3.7; D-12 to D-15, D-20, INV-1, INV-6, INV-7).

Every "nothing arrives" case ends with a change that must arrive, so silence is shown, not assumed.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    Prohibition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy, load_role_definitions
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    SseSettings,
    ToolkitSettings,
)
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.files.domain.generated.rp_files import DeleteFile
from rdf_persistence.provenance.domain.generated.rp_provenance import Generation, Invalidation
from rdf_persistence.testkit import OpenedStream, open_event_stream, wait_until_async
from tests.events_follow import (
    FOLLOW_TIMEOUT,
    TIMEOUT,
    listening,
    posting,
    replace,
    reshape_grants,
)
from tests.feature.protected_slots_steps import SLOTS_POLICY
from tests.fixtures.library.domain.generated.books_activities import ShelveBooks
from tests.scene import Scene
from tests.toy import ROLES, graph_of
from tests.toy_service import ADA, DUNE_BODY, RITA, TENANT_BODY, ToyService, principal_of

FOLLOWS = "A client follows a tenant's changes over GraphQL"
pytestmark = pytest.mark.spec("rp-graphql-surface", FOLLOWS)

SSE = "text/event-stream"
FOLLOW = (
    "subscription { activities { kind changed { id version aggregate"
    " { ... on Book { label } } } } }"
)
HIDDEN = "Forbidden Title"
LONG = {"access_ttl_seconds": 3600.0}  # only a message's own read of the access can see a change


@asynccontextmanager
async def library(
    *, rules: AccessPolicy | None = None, sse: Any = None, queue: int = 100, **graphql: Any
) -> AsyncIterator[Scene]:
    settings = ToolkitSettings(
        graphql=GraphqlSettings(enabled=True, **graphql),
        sse=SseSettings(**(sse or {})),
        events=EventSettings(hub_queue_size=queue),
    )
    toy = ToyService(toolkit=settings, rules=rules)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await toy.kit.relay.run_once()
        yield scene


@pytest.fixture
async def streams() -> AsyncIterator[set[asyncio.Task]]:
    opened: set[asyncio.Task] = set()
    yield opened
    for task in opened:
        task.cancel()
    await asyncio.gather(*opened, return_exceptions=True)


async def follow(
    streams: set[asyncio.Task],
    scene: Scene,
    query: str = FOLLOW,
    *,
    who: str = RITA,
    events: int = 1,
    chunks: list[bytes] | None = None,
    wrap: Any = lambda app: app,
    **given: Any,
) -> "asyncio.Task[OpenedStream]":
    """Post ``query`` as ``who``; returns once the stream follows. ``given`` is headers."""
    hub = scene.service.kit.hub
    before = hub.followers(scene.tenant_iri)
    body = {"query": query}
    app = posting(scene.service.app, json.dumps(body).encode(), [] if chunks is None else chunks)
    headers = {**scene.headers(who), "Accept": SSE, "Content-Type": "application/json", **given}
    task = asyncio.ensure_future(
        open_event_stream(
            wrap(app),
            f"{scene.tenant}/rp-graphql",
            headers=headers,
            events=events,
            timeout=FOLLOW_TIMEOUT,
        )
    )
    streams.add(task)
    await listening(hub, scene.tenant_iri, before + 1)
    return task


def bodies(opened: OpenedStream) -> list[Any]:
    return [json.loads(event.data or "") for event in opened.events if event.event == "next"]


def events_named(text: str) -> list[str]:
    return [line.removeprefix("event: ") for line in text.split("\n") if line.startswith("event: ")]


def changes(body: Any) -> list[dict[str, Any]]:
    assert "errors" not in body, body
    return body["data"]["activities"]["changed"]


def ids(body: Any) -> list[str]:
    return [change["id"] for change in changes(body)]


def ban(who: str, iri: str):
    def edit(held: GrantSet) -> GrantSet:
        no = Prohibition(assignee=principal_of(who), target=graph_of(iri), action=Action.READ)
        return GrantSet(grants=held.grants, prohibitions=[*(held.prohibitions or []), no])

    return edit


async def make(scene: Scene, kind: str, body: dict[str, Any]) -> tuple[str, str, str]:
    """POST as ada, not relayed: ``(IRI, path, ETag)``."""
    made = await scene.http.post(f"{scene.tenant}/{kind}", json=body, headers=scene.headers(ADA))
    assert made.status_code == 201, made.text
    return made.json()["id"], made.headers["location"], made.headers["etag"]


async def hidden_book(scene: Scene) -> tuple[str, str, str]:
    """A book rita is prohibited from reading, everything about its making already relayed."""
    iri, path, etag = await make(scene, "books", {**DUNE_BODY, "label": HIDDEN})
    await reshape_grants(scene, ban(RITA, iri))
    await scene.service.kit.relay.run_once()
    return iri, path, etag


# 1: one case per activity kind on a book the caller may not read


async def acted(scene: Scene, kind: str, iri: str, path: str, etag: str) -> None:
    ada = scene.headers(ADA, **{"If-Match": etag})
    if kind == "replace":
        await replace(scene, path, etag, f"{HIDDEN} II")
        return
    if kind in ("delete-file", "shelve"):  # no generic route makes them
        kit = scene.service.kit
        at = "2026-01-02T03:04:05Z"
        name = f"{scene.tenant_iri}/activities/{kind}"
        part = {"activity": name, "at_time": at, "entity_version": "v"}
        if kind == "delete-file":
            gone = Invalidation(**part, entity=iri)
            activity: Any = DeleteFile(id=name, used_resource=iri, invalidations=[gone])
        else:  # it used the hidden book and generated the readable one: dropped whole
            made = Generation(**part, entity=scene.book_iri)
            activity = ShelveBooks(id=name, used_resource=iri, generations=[made])
        kit.hub.offer(scene.tenant_iri, activity)
        return
    if kind == "transition":
        done = await scene.http.post(
            f"{path}/transitions", json={"target_state": "in_review"}, headers=ada
        )
    elif kind == "assignment":
        body = {"assigned_to": [principal_of(ADA)]}
        done = await scene.http.put(f"{path}/assignees", json=body, headers=ada)
    elif kind == "comment":
        body = {"body_value": HIDDEN}
        done = await scene.http.post(f"{path}/comments", json=body, headers=scene.headers(ADA))
    else:
        done = await scene.http.delete(path, headers=ada)
    assert done.status_code < 300, done.text
    await scene.service.kit.relay.run_once()


KINDS = {  # Add is attack 3's: its IRI is only known once it is made
    "replace": "Replace",
    "transition": "Transition",
    "assignment": "Assignment",
    "comment": "PostComment",
    "remove": "Remove",
    "delete-file": "DeleteFile",
    "shelve": "ShelveBooks",
}


@pytest.mark.parametrize("kind", KINDS)
async def test_no_activity_kind_on_an_unreadable_book_is_a_message(
    kind: str, streams: set[asyncio.Task]
) -> None:
    async with library() as scene:
        iri, path, etag = await hidden_book(scene)
        chunks: list[bytes] = []
        stream = await follow(streams, scene, chunks=chunks)
        witness = await follow(streams, scene, who=ADA)
        await acted(scene, kind, iri, path, etag)
        await replace(scene, scene.book, scene.book_etag, "Readable")
        (offered,) = bodies(await witness)
        assert offered["data"]["activities"]["kind"] == KINDS[kind], "the activity was offered"
        (first,) = bodies(await stream)
        assert ids(first) == [scene.book_iri], first
        assert iri.encode() not in b"".join(chunks)
        assert HIDDEN.encode() not in b"".join(chunks)


# 2: one activity of a readable and an unreadable book


async def test_one_transaction_names_only_the_readable_book(streams: set[asyncio.Task]) -> None:
    async with library() as scene:
        iri, path, etag = await hidden_book(scene)
        chunks: list[bytes] = []
        stream = await follow(streams, scene, chunks=chunks)
        operations = [
            {
                "method": "PUT",
                "rp_path": "books",
                "id": book.rsplit("/", 1)[1],
                "if_match": tag,
                "body": {**DUNE_BODY, "label": label},
            }
            for book, tag, label in [
                (path, etag, f"{HIDDEN} II"),
                (scene.book, scene.book_etag, "Both"),
            ]
        ]
        done = await scene.http.post(
            f"{scene.tenant}/rp-transactions",
            json={"operations": operations},
            headers=scene.headers(ADA),
        )
        assert done.status_code == 200, done.text
        await scene.service.kit.relay.run_once()
        (body,) = bodies(await stream)
        assert ids(body) == [scene.book_iri], body
        raw = b"".join(chunks)
        assert iri.encode() not in raw
        assert HIDDEN.encode() not in raw


# 3: a Prohibition between the activity (an Add) and its message


async def test_a_prohibition_added_before_the_message_stops_it(
    streams: set[asyncio.Task], monkeypatch: pytest.MonkeyPatch
) -> None:
    async with library(sse=LONG) as scene:
        chunks: list[bytes] = []
        stream = await follow(streams, scene, chunks=chunks)
        gate = scene.service.kit.gate
        asked, banned, read = asyncio.Event(), asyncio.Event(), gate.tenant_access

        async def held(caller: Any, *args: Any) -> Any:
            if caller.principal == principal_of(RITA):  # her message's own read waits for the ban
                asked.set()
                await banned.wait()
            return await read(caller, *args)

        monkeypatch.setattr(gate, "tenant_access", held)  # X2
        iri, _, _ = await make(scene, "books", {**DUNE_BODY, "label": HIDDEN})
        await scene.service.kit.relay.run_once()
        await asyncio.wait_for(asked.wait(), TIMEOUT)  # the Add is in the stream's hands
        await reshape_grants(scene, ban(RITA, iri))
        banned.set()
        await replace(scene, scene.book, scene.book_etag, "Readable")
        first = bodies(await stream)[0]
        assert ids(first) == [scene.book_iri], first
        assert iri.encode() not in b"".join(chunks)
        assert HIDDEN.encode() not in b"".join(chunks)


@pytest.mark.spec("rp-graphql-surface", FOLLOWS, "a client comes back")
async def test_a_resume_reads_the_history_by_the_access_of_now(
    streams: set[asyncio.Task],
) -> None:
    async with library() as scene:
        first = await follow(streams, scene)
        etag = await replace(scene, scene.book, scene.book_etag, "Seen")
        (seen,) = (await first).events
        iri, _, _ = await make(scene, "books", {**DUNE_BODY, "label": HIDDEN})
        await replace(scene, scene.book, etag, "Missed")
        await reshape_grants(scene, ban(RITA, iri))
        chunks: list[bytes] = []
        again = await follow(streams, scene, chunks=chunks, **{"Last-Event-ID": seen.id})
        (missed,) = bodies(await again)
        assert ids(missed) == [scene.book_iri], missed
        assert iri.encode() not in b"".join(chunks)


# 4 and 9: protected slots, and a role that gets weaker


def slot_policy() -> AccessPolicy:
    """The toy's roles and the slot file's, ``SpecialIssue.theme`` protected too."""
    document = load_policy(SLOTS_POLICY)
    toy = load_role_definitions(ROLES)
    known = {role.role for role in toy}
    theme = document.slots[0].model_copy(
        update={"class_name": "SpecialIssue", "slot_name": "theme"}
    )
    roles = [*toy, *(role for role in document.roles if role.role not in known)]
    return AccessPolicy.from_document(
        document.model_copy(update={"roles": roles, "slots": [*document.slots, theme]})
    )


SELECTION = (
    "... on Book { label published sequel_of { published } ...Deep } ... on SpecialIssue { theme }"
)
DEEP = " fragment Deep on Book { again: published }"


async def test_a_protected_slot_is_answered_as_a_query_answers_it(
    streams: set[asyncio.Task],
) -> None:
    async with library(rules=slot_policy(), max_depth=10) as scene:
        dated = {**DUNE_BODY, "published": "2020-01-01"}
        first, _, _ = await make(scene, "books", {**dated, "label": "first"})
        await scene.service.kit.relay.run_once()
        query = "subscription { activities { changed { aggregate {" + SELECTION + "} } } }" + DEEP
        stream = await follow(streams, scene, query, events=2)
        second, _, _ = await make(scene, "books", {**dated, "label": "then", "sequel_of": first})
        issue = {"type": "SpecialIssue", "label": "one", "description": "d", "theme": "Secret"}
        special, _, _ = await make(scene, "magazines", issue)
        await scene.service.kit.relay.run_once()
        got = [changes(body)[0]["aggregate"] for body in bodies(await stream)]
        asked = await scene.http.post(
            f"{scene.tenant}/rp-graphql",
            json={
                "query": f'{{ b: book(id: "{second}") {{ label published sequel_of {{ published }}'
                f' ...Deep }} m: magazine(id: "{special}") {{ ... on SpecialIssue {{ theme }} }} }}'
                + DEEP
            },
            headers=scene.headers(RITA),
        )
        assert got == [asked.json()["data"]["b"], asked.json()["data"]["m"]], asked.text
        assert "2020-01-01" not in str(got), got
        assert "Secret" not in str(got), got


async def test_a_weaker_role_shows_the_weaker_view_from_the_next_message(
    streams: set[asyncio.Task],
) -> None:
    def holding(role: str):
        def edit(held: GrantSet) -> GrantSet:
            others = [g for g in held.grants or [] if g.assignee != principal_of("mia")]
            mia = Grant(assignee=principal_of("mia"), target=held.grants[0].target, role=role)
            return GrantSet(grants=[*others, mia])

        return edit

    async with library(rules=slot_policy(), sse=LONG) as scene:
        await reshape_grants(scene, holding("cataloguer"))
        await scene.service.kit.relay.run_once()
        query = (
            "subscription { activities { changed { aggregate { ... on Book { published } } } } }"
        )
        chunks: list[bytes] = []
        stream = await follow(streams, scene, query, who="mia", events=2, chunks=chunks)

        async def publish(etag: str) -> str:
            done = await scene.http.put(
                scene.book,
                json={**DUNE_BODY, "published": "2020-01-01"},
                headers=scene.headers(ADA, **{"If-Match": etag}),
            )
            assert done.status_code == 200, done.text
            await scene.service.kit.relay.run_once()
            return done.headers["etag"]

        etag = await publish(scene.book_etag)

        async def first_sent() -> bool:  # before the role changes
            return any(b"2020-01-01" in chunk for chunk in chunks)

        await wait_until_async(first_sent, "the first message", timeout=TIMEOUT, poll_seconds=0.001)
        await reshape_grants(scene, holding("reader"))
        await replace(scene, scene.book, etag, "Again")
        dates = [changes(body)[0]["aggregate"]["published"] for body in bodies(await stream)]
        assert dates == ["2020-01-01", None], dates


# a tenant that goes while it is followed


@pytest.mark.spec("rp-graphql-surface", FOLLOWS, "access lost while subscribed")
async def test_a_deleted_tenant_completes_with_the_problem(streams: set[asyncio.Task]) -> None:
    async with library(sse={"keep_alive_seconds": 0.05, "access_ttl_seconds": 0.001}) as scene:
        kit = scene.service.kit
        actions = [Action.READ, Action.ADMINISTER]
        root = RoleDefinition(role="superuser", level=RoleLevel.SYSTEM, actions=actions)
        rules = AccessRules([*load_role_definitions(ROLES), root]).with_iris(kit.iris)
        kit.policy = kit.policy.with_rules(rules)
        stream = await follow(streams, scene, events=5)
        headers = scene.headers("root", "superuser", **{"If-Match": scene.access_etag})
        done = await scene.http.delete(scene.tenant, headers=headers)
        assert done.status_code == 204, done.text
        await scene.service.kit.relay.run_once()
        opened = await stream
        assert [event.event for event in opened.events] == ["next", "complete"], opened
        assert bodies(opened)[0]["errors"][0]["extensions"]["problem"]["status"] == 404, opened


# 5: another tenant


async def test_another_tenant_s_changes_and_ids_stay_out(streams: set[asyncio.Task]) -> None:
    async with library() as scene:
        made = await scene.http.post("/libraries", json=TENANT_BODY, headers=scene.headers(ADA))
        other = Scene(scene.service, scene.http)
        other.tenant, other.tenant_iri = made.headers["location"], made.json()["id"]
        await scene.service.kit.relay.run_once()
        theirs = await follow(streams, other, who=ADA)
        foreign, _, _ = await make(other, "books", DUNE_BODY)
        await scene.service.kit.relay.run_once()
        (event,) = (await theirs).events
        chunks: list[bytes] = []
        ours = await follow(
            streams, scene, who=ADA, events=2, chunks=chunks, **{"Last-Event-ID": event.id}
        )
        await make(other, "books", DUNE_BODY)
        await replace(scene, scene.book, scene.book_etag, "Ours")
        reset, live = bodies(await ours)
        assert reset == {"data": None, "extensions": {"reset": True}}
        assert ids(live) == [scene.book_iri], live
        assert foreign.encode() not in b"".join(chunks)
        assert other.tenant_iri.encode() not in b"".join(chunks)


# 6: a client that leaves


class Sessions:
    """A spy on the kit's checked sessions; ``hold`` keeps the next one inside until cancelled."""

    def __init__(self, scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
        self.opened = self.closed = 0
        self.hold, self.inside = False, asyncio.Event()
        self._open = scene.service.kit.checked_session
        monkeypatch.setattr(scene.service.kit, "checked_session", self)  # X2

    @asynccontextmanager
    async def __call__(self, *args: Any) -> AsyncIterator[Any]:
        async with self._open(*args) as session:
            self.opened += 1
            try:
                if self.hold:
                    self.inside.set()
                    await asyncio.Event().wait()
                yield session
            finally:
                self.closed += 1


@pytest.mark.parametrize("where", ["between-messages", "at-the-access-read", "at-the-history-read"])
async def test_a_client_that_leaves_leaves_nothing_open(
    where: str, streams: set[asyncio.Task], monkeypatch: pytest.MonkeyPatch
) -> None:
    async with library() as scene:
        hub = scene.service.kit.hub
        sessions = Sessions(scene, monkeypatch)
        if where == "between-messages":
            stream = await follow(streams, scene)
            await replace(scene, scene.book, scene.book_etag, "One")
            assert len((await stream).events) == 1  # it left after the message
        elif where == "at-the-history-read":
            first = await follow(streams, scene)
            await replace(scene, scene.book, scene.book_etag, "One")
            (seen,) = (await first).events
            sessions.hold = True
            stream = await follow(streams, scene, **{"Last-Event-ID": seen.id})
            await asyncio.wait_for(sessions.inside.wait(), TIMEOUT)
        else:
            stream = await follow(streams, scene)
            inside, gate = asyncio.Event(), scene.service.kit.gate

            async def held(*_: Any) -> Any:
                inside.set()
                await asyncio.Event().wait()

            monkeypatch.setattr(gate, "tenant_access", held)  # X2
            await replace(scene, scene.book, scene.book_etag, "Held")
            await asyncio.wait_for(inside.wait(), TIMEOUT)
        stream.cancel()
        await asyncio.gather(stream, return_exceptions=True)
        assert sessions.opened == sessions.closed, (sessions.opened, sessions.closed)
        assert hub.followers(scene.tenant_iri) == 0


# 7: documents that ask for more than the one field


@pytest.mark.parametrize(
    "query",
    [
        "subscription { ...A ...B } fragment A on Subscription { a: activities { id } }"
        " fragment B on Subscription { b: activities { id } }",
        "subscription { activities { id } ... on Subscription { b: activities { id } } }",
        "subscription { activities { id } __typename }",
        "subscription { __typename }",
        "subscription { ...F } fragment F on Subscription { activities { id } __typename }",
        "subscription { __schema { types { name } } }",
        'subscription { __type(name: "Book") { name } }',
    ],
    ids=[
        "named-spreads",
        "inline-fragment",
        "typename-beside",
        "typename-alone",
        "typename-in-a-spread",
        "schema",
        "type",
    ],
)
async def test_a_root_that_is_not_the_one_field_is_refused_and_follows_nothing(
    query: str,
) -> None:
    async with library() as scene:
        headers = scene.headers(RITA, Accept=SSE)
        url = f"{scene.tenant}/rp-graphql"
        answer = await scene.http.post(url, json={"query": query}, headers=headers)
        assert events_named(answer.text) == ["next", "complete"], answer.text
        body = json.loads(answer.text.split("data: ", 1)[1].split("\n", 1)[0])
        assert body["errors"], body
        assert "data" not in body, body
        assert scene.service.kit.hub.followers(scene.tenant_iri) == 0


# 8: a slow client


async def test_a_slow_client_is_closed_and_resumes_without_loss_or_repeat(
    streams: set[asyncio.Task],
) -> None:
    async with library(queue=2) as scene:
        blocked, gate = asyncio.Event(), asyncio.Event()

        def slow(app: Any) -> Any:
            async def asgi(scope: Any, receive: Any, send: Any) -> None:
                async def held(message: Any) -> None:
                    if message.get("body"):
                        blocked.set()
                        await gate.wait()
                    await send(message)

                await app(scope, receive, held)

            return asgi

        stream = await follow(streams, scene, events=10, wrap=slow)
        etags = [scene.book_etag]
        etags.append(await replace(scene, scene.book, etags[-1], "1"))
        await asyncio.wait_for(blocked.wait(), TIMEOUT)
        for label in "234":  # two fill the queue, the third overflows it
            etags.append(await replace(scene, scene.book, etags[-1], label))
        assert scene.service.kit.hub.followers(scene.tenant_iri) == 0, "dropped by the hub"
        gate.set()
        opened = await stream
        assert [event.event for event in opened.events] == ["next"], "closed without complete"
        again = await follow(streams, scene, events=4, **{"Last-Event-ID": opened.events[0].id})
        etags.append(await replace(scene, scene.book, etags[-1], "5"))
        resumed = await again
        got = [changes(body)[0]["version"] for body in bodies(opened) + bodies(resumed)]
        assert [f'"{version}"' for version in got] == etags[1:], got


# 10: one document, several operations

MANY = (
    'mutation M { createAuthor(input: {label: "n", description: "d"}) { id } }'
    " subscription S { activities { id } } query Q { authorPage { total } }"
)


async def test_each_operation_of_a_document_is_answered_as_its_own_kind(
    streams: set[asyncio.Task],
) -> None:
    async with library(allow_writes=True) as scene:
        url = f"{scene.tenant}/rp-graphql"

        async def ask(name: str | None, **headers: str) -> Any:
            body = {"query": MANY, "operationName": name}
            return await scene.http.post(url, json=body, headers=scene.headers(ADA, **headers))

        async def authors() -> int:
            return (await ask("Q")).json()["data"]["authorPage"]["total"]

        assert (await ask("S")).status_code == 406
        unnamed = await ask(None, Accept=SSE)
        assert events_named(unnamed.text) == ["next", "complete"], unnamed.text
        assert '"errors"' in unnamed.text, unnamed.text
        assert await authors() == 0, "nothing was run"
        ran = await ask("M", Accept=SSE)
        assert events_named(ran.text) == ["next", "complete"], ran.text
        assert await authors() == 1, "once"
        assert scene.service.kit.hub.followers(scene.tenant_iri) == 0


# 11: the bounds, in a message


async def test_max_aggregates_refuses_in_a_message_as_it_refuses_a_query(
    streams: set[asyncio.Task],
) -> None:
    async with library(max_aggregates=1, max_depth=10) as scene:
        kit = scene.service.kit
        picked = "label sequel_of { label }"
        query = f"subscription {{ activities {{ changed {{ aggregate {{ ... on Book {{ {picked} }} }} }} }} }}"
        stream = await follow(streams, scene, query)
        second, _, _ = await make(
            scene, "books", {**DUNE_BODY, "label": "next", "sequel_of": scene.book_iri}
        )
        await kit.relay.run_once()
        (message,) = bodies(await stream)
        asked = await scene.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": f'{{ book(id: "{second}") {{ {picked} }} }}'},
            headers=scene.headers(RITA),
        )
        problems = [e["extensions"]["problem"] for e in message["errors"]]
        assert problems == [e["extensions"]["problem"] for e in asked.json()["errors"]], message


# 12: the wire

FORGED = 'a\n\ndata: {"x":1}\n\nevent: complete\ndata: \r\n\rid: z\u2028\u2029\x85\x0bend'


async def test_a_title_cannot_forge_the_framing(streams: set[asyncio.Task]) -> None:
    async with library() as scene:
        chunks: list[bytes] = []
        stream = await follow(streams, scene, events=2, chunks=chunks)
        etag = await replace(scene, scene.book, scene.book_etag, FORGED)
        await replace(scene, scene.book, etag, "after")
        opened = await stream
        assert [event.event for event in opened.events] == ["next", "next"], opened
        assert changes(bodies(opened)[1])[0]["aggregate"] == {"label": "after"}
        lines = b"".join(chunks).replace(b"\r", b"\n").split(b"\n")
        fields = [line.split(b":", 1)[0] for line in lines if line]
        assert fields == [b"event", b"data", b"id"] * 2, fields


@pytest.mark.parametrize(
    "sent",
    ["", "urn:x> } ; DROP ALL ; {", "é\x00", "x" * 9000, "{tenant}/activities/../../x> }"],
    ids=["empty", "sparql", "bytes", "long", "tenant-shaped"],
)
async def test_an_odd_last_event_id_is_a_reset_and_no_error(
    sent: str, streams: set[asyncio.Task]
) -> None:
    async with library() as scene:
        odd = sent.replace("{tenant}", scene.tenant_iri)
        stream = await follow(streams, scene, events=2, **{"Last-Event-ID": odd})
        await replace(scene, scene.book, scene.book_etag, "Live")
        reset, live = bodies(await stream)
        assert reset == {"data": None, "extensions": {"reset": True}}
        assert ids(live) == [scene.book_iri], live
