"""The row "follow changes" of ``graphql_parity.feature`` (graphql-read-write D-12, D-13, D-18).

One tenant: a caller follows ``rp-events`` and the GraphQL subscription at once while a librarian
writes. ``tests.parity_world`` holds the steps. Each stream is read by its own code here, so the
comparison does not lean on the translation it tests.
"""

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.testkit import OpenedStream, open_event_stream, wait_until_async
from tests.events_follow import FOLLOW_TIMEOUT, events_of, listening, posting
from tests.scene import Scene
from tests.toy import graph_of
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService, principal_of

FOLLOWERS = {"an editor": "ed", "a reader with a Prohibition": RITA}
CLOSED = "emma"  # the book the reader is prohibited to read
# What the writes of ``followed`` publish, in order: the kind, the book and the title it then has.
WRITTEN = (
    ("Add", "emma", "Emma"),  # before the streams opened, so it comes as what was missed
    ("Add", "ulysses", "Ulysses"),
    ("Replace", "emma", "Emma revised"),
    ("Replace", "dune", "Dune revised"),
    ("Transition", "emma", "Emma revised"),
    ("Transition", "dune", "Dune revised"),
    ("Remove", "emma", None),
    ("Remove", "dune", None),  # visible to both, last: whatever leaked would come before it
)
SUBSCRIPTION = (
    "subscription { activities { id kind changed"
    " { id version aggregate { ... on Book { label } } } } }"
)


@dataclass
class Message:
    """One activity as a surface told it: its IRI, its kind and each changed entity's version."""

    id: str
    kind: str
    changed: list[tuple[str, str | None]]


@dataclass
class Followed:
    """What both surfaces told one caller, and what the writes say the caller must have been told."""

    events: list[Message]
    subscription: list[Message]
    titles: list[list[str | None]]  # of each subscription message
    expected: list[tuple[str, list[tuple[str, str | None]]]]
    expected_titles: list[list[str | None]]
    closed_iri: str
    said: str  # everything both streams sent


class _Librarian:
    """``ada``'s writes to the tenant, each relayed; ``books`` is each book's IRI, path and ETag."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.books = {"dune": (scene.book_iri, scene.book, scene.book_etag)}

    async def _ok(self, method: str, path: str, etag: str = "", **body: Any) -> Any:
        headers = self.scene.headers(ADA, **({"If-Match": etag} if etag else {}))
        answer = await self.scene.http.request(method, path, headers=headers, json=body or None)
        assert answer.is_success, answer.text
        await self.scene.service.kit.relay.run_once()
        return answer

    async def write(self, kind: str, name: str, title: str | None) -> str | None:
        """Do one of ``WRITTEN``; the version it made, or None for a removal."""
        body = {**DUNE_BODY, "label": title}
        if kind == "Add":
            made = await self._ok("POST", f"{self.scene.tenant}/books", **body)
            etag = made.headers["etag"]
            self.books[name] = made.json()["id"], made.headers["location"], etag
            return etag.strip('"')
        iri, path, etag = self.books[name]
        if kind == "Remove":
            await self._ok("DELETE", path, etag)
            return None
        if kind == "Replace":
            etag = (await self._ok("PUT", path, etag, **body)).headers["etag"]
        else:
            await self._ok("POST", f"{path}/transitions", etag, target_state="in_review")
            read = await self.scene.http.get(path, headers=self.scene.headers(ADA))
            etag = read.headers["etag"]
        self.books[name] = iri, path, etag
        return etag.strip('"')


async def _last_had(librarian: _Librarian) -> str:
    """The IRI of an activity to resume after.

    The replay after it brings the closed book's creation, which no Prohibition could name before the
    book was there.
    """
    scene = librarian.scene
    await scene.service.kit.relay.run_once()
    stream = asyncio.ensure_future(
        open_event_stream(
            scene.service.app,
            events_of(scene, ""),
            headers=scene.headers(ADA),
            events=1,
            timeout=FOLLOW_TIMEOUT,
        )
    )
    await listening(scene.service.kit.hub, scene.tenant_iri)
    await librarian.write("Replace", "dune", "Dune, as it was")
    return (await stream).events[0].id or ""


async def _prohibit(scene: Scene, closed_iri: str) -> None:
    """Two librarians, and a reader who may not read the closed book."""
    roles = {ADA: "librarian", "ed": "librarian", RITA: "reader"}
    grants = [
        Grant(assignee=principal_of(name), target=scene.tenant_iri, role=role)
        for name, role in roles.items()
    ]
    ban = Prohibition(assignee=principal_of(RITA), target=graph_of(closed_iri), action=Action.READ)
    scene.access_etag = await scene.set_grants(GrantSet(grants=grants, prohibitions=[ban]))
    await scene.service.kit.relay.run_once()


async def followed(service: ToyService, http: Any, who: str) -> Followed:
    """Write to a tenant of its own while ``who`` follows both surfaces."""
    scene = await Scene.set_up(service, http)
    librarian = _Librarian(scene)
    resume = {"Last-Event-ID": await _last_had(librarian)}
    versions = [await librarian.write(*WRITTEN[0])]
    closed_iri = librarian.books[CLOSED][0]
    await _prohibit(scene, closed_iri)

    seen = [write for write in WRITTEN if who != RITA or write[1] != CLOSED]
    chunks: list[bytes] = []
    body = json.dumps({"query": SUBSCRIPTION}).encode()

    def opening(app: Any, url: str, **headers: str) -> "asyncio.Task[OpenedStream]":
        return asyncio.ensure_future(
            open_event_stream(
                app,
                url,
                headers={**scene.headers(who), **resume, **headers},
                events=len(seen),
                timeout=FOLLOW_TIMEOUT,
            )
        )

    events = opening(service.app, events_of(scene, ""))
    subscription = opening(
        posting(service.app, body, chunks),
        f"{scene.tenant}/rp-graphql",
        **{"Accept": "text/event-stream", "Content-Type": "application/json"},
    )

    async def told(done: int) -> None:
        """Until the subscription sent the messages of the first ``done`` writes that ``who`` sees.

        A message reads the book when it is made, so the next write waits for it.
        """
        due = sum(write in seen for write in WRITTEN[:done])

        async def sent() -> bool:
            return sum(chunk.count(b"event: next") for chunk in chunks) >= due

        await wait_until_async(
            sent, f"{due} messages of the subscription", timeout=FOLLOW_TIMEOUT, poll_seconds=0.001
        )

    try:
        await listening(service.kit.hub, scene.tenant_iri, 2)
        await told(1)
        for write in WRITTEN[1:]:
            versions.append(await librarian.write(*write))
            await told(len(versions))
        rest, graphql = await events, await subscription
    finally:
        events.cancel()
        subscription.cancel()
        await asyncio.gather(events, subscription, return_exceptions=True)

    nexts = [json.loads(event.data or "") for event in graphql.events]
    assert not any("errors" in body for body in nexts), nexts
    activities = [body["data"]["activities"] for body in nexts]
    expected = [
        (write[0], [(librarian.books[write[1]][0], version)])
        for write, version in zip(WRITTEN, versions, strict=True)
        if write in seen
    ]
    return Followed(
        events=[_of_event(event) for event in rest.events],
        subscription=[
            Message(a["id"], a["kind"], [(c["id"], c["version"]) for c in a["changed"]])
            for a in activities
        ],
        titles=[[(c["aggregate"] or {}).get("label") for c in a["changed"]] for a in activities],
        expected=expected,
        expected_titles=[[title] for _, _, title in seen],
        closed_iri=closed_iri,
        said=repr((rest.events, graphql.events)),
    )


async def refused_follow(world: Any, who: str) -> list[tuple[int, dict[str, Any]]]:
    """The status and problem, without ``instance``, of ``rp-events`` and of the subscription."""
    first, second = world.first.scene, world.second.scene
    stream = {"Accept": "text/event-stream"}
    requests = (
        world.http.get(events_of(first, ""), headers=first.headers(who, **stream)),
        world.http.post(
            f"{second.tenant}/rp-graphql",
            json={"query": SUBSCRIPTION},
            headers=second.headers(who, **stream),
        ),
    )
    said = []
    for request in requests:  # a stream opened by mistake would never end
        answer = await asyncio.wait_for(request, FOLLOW_TIMEOUT)
        problem = answer.json()
        problem.pop("instance", None)
        said.append((answer.status_code, problem))
    return said


def _of_event(event: Any) -> Message:
    """The message of one event of ``rp-events``: what it generated, then what it only invalidated."""
    data = json.loads(event.data or "")
    changed = {part["entity"]: part.get("entity_version") for part in data.get("generations") or []}
    for part in data.get("invalidations") or []:
        changed.setdefault(part["entity"], None)
    return Message(event.id or "", event.event or "", list(changed.items()))
