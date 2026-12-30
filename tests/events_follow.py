"""Following a tenant's events over the toy service: what the route tests and the feature share.

The stream is read with the testkit's ``open_event_stream``: ``httpx``'s in-process transport waits for
the end of a response, and these responses end only when the follower leaves.
"""

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import SseSettings
from rdf_persistence.api.entrypoints.sse import add_events_route
from rdf_persistence.events.services.event_hub import EventHub
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.testkit import OpenedStream, open_event_stream, wait_until_async
from tests.scene import Scene
from tests.toy_service import DUNE_BODY, RITA, ToyService, principal_of

# A wait ends as soon as its condition holds, so the bound costs nothing when green; 3 s was too
# short on a loaded CI runner.
TIMEOUT = 30.0
# The deadline of ``open_event_stream`` runs from the call, so it also covers the test's own commits; a
# passing stream returns as soon as its events came, so the bound costs nothing when green. It stays
# under the 120 s of pytest.ini, so a stream that stops is named before pytest stops the test.
FOLLOW_TIMEOUT = 90.0
WEEK = timedelta(days=7)
KEEP_ALIVE = 0.05
SSE = "text/event-stream"
FOLLOW = (
    "subscription { activities { kind changed { id version aggregate"
    " { ... on Book { label } } } } }"
)


async def listening(hub: EventHub, tenant: str, n: int = 1) -> None:
    """Until ``n`` followers are subscribed to ``tenant`` on ``hub``: the stream is reading from now on."""

    async def subscribed() -> bool:
        return hub.followers(tenant) >= n

    await wait_until_async(subscribed, "the stream follows", timeout=TIMEOUT, poll_seconds=0.001)


async def drained(hub: EventHub, tenant: str) -> None:
    """Until every follower of ``tenant`` has taken what was offered: its first item is dequeued first."""

    async def empty() -> bool:
        return hub.backlog(tenant) == 0

    await wait_until_async(
        empty, "the stream took what was offered", timeout=TIMEOUT, poll_seconds=0.001
    )


def opening(
    streams: set[asyncio.Task],
    scene: Scene,
    who: str = "rita",
    prefix: str = "/fast",
    events: int = 0,
    **headers: str,
) -> "asyncio.Task[OpenedStream]":
    """Start reading the tenant's stream as ``who``; await the task for the status, headers and events."""
    task = asyncio.ensure_future(
        open_event_stream(
            scene.service.app,
            events_of(scene, prefix),
            headers={**scene.headers(who), **headers},
            events=events,
            timeout=FOLLOW_TIMEOUT,
        )
    )
    streams.add(task)
    return task


def posting(app: Any, body: bytes, chunks: list[bytes]) -> Any:
    """``app``, with the reader's ``GET`` sent on as a ``POST`` of ``body``; ``chunks`` keeps the raw answer."""

    async def asgi(scope: Any, receive: Any, send: Any) -> None:
        fed = False

        async def received() -> Any:
            nonlocal fed
            message = await receive()
            if not fed:
                fed, message = True, {**message, "body": body}
            return message

        async def sending(message: Any) -> None:
            chunks.append(message.get("body", b""))
            await send(message)

        await app({**scope, "method": "POST"}, received, sending)

    return asgi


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
    """Post the GraphQL ``query`` as ``who``; returns once the stream follows. ``given`` is headers."""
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
    """The GraphQL answers of a stream ``follow`` opened."""
    return [json.loads(event.data or "") for event in opened.events if event.event == "next"]


def changes(body: Any) -> list[dict[str, Any]]:
    """The changes of one GraphQL answer, which holds no error."""
    assert "errors" not in body, body
    return body["data"]["activities"]["changed"]


def short_times(**changes) -> SseSettings:
    """The settings of the route with the short times these tests need, ``changes`` on top."""
    return SseSettings(
        **{
            "access_ttl_seconds": 0.001,
            "keep_alive_seconds": KEEP_ALIVE,
            "resume_window_seconds": WEEK.total_seconds(),
            **changes,
        }
    )


def mount(service: ToyService, prefix: str, **changes) -> str:
    """The route of the tenants' events again, under ``prefix``, with short times; its prefix."""
    router = APIRouter()
    settings = {"sse": short_times(), "clock": lambda: datetime.now(UTC), **changes}
    add_events_route(router, service.kit, **settings)
    service.app.include_router(router, prefix=prefix)
    return prefix


def events_of(scene: Scene, prefix: str = "/fast") -> str:
    return f"{prefix}{scene.tenant}/rp-events"


async def replace(scene: Scene, path: str, etag: str, label: str) -> str:
    """Replace a book as ada, relay what that commits; the book's new ETag."""
    response = await scene.http.put(
        path,
        json={**DUNE_BODY, "label": label},
        headers=scene.headers("ada", **{"If-Match": etag}),
    )
    assert response.status_code == 200, response.text
    await scene.service.kit.relay.run_once()
    return response.headers["etag"]


async def another_book(scene: Scene) -> tuple[str, str, str]:
    """A second book: ``(IRI, path, ETag)``."""
    made = await scene.http.post(
        f"{scene.tenant}/books", json={**DUNE_BODY, "label": "Emma"}, headers=scene.headers("ada")
    )
    assert made.status_code == 201, made.text
    await scene.service.kit.relay.run_once()
    return made.json()["id"], made.headers["location"], made.headers["etag"]


async def reshape_grants(scene: Scene, edit: Callable[[GrantSet], GrantSet]) -> None:
    held = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers("ada"))
    scene.access_etag = held.headers["etag"]
    scene.access_etag = await scene.set_grants(edit(GrantSet.model_validate(held.json())))


def with_carol(*, hide: str | None = None) -> Callable[[GrantSet], GrantSet]:
    """Add carol as a reader of the tenant, barred from reading ``hide`` if given."""

    def edit(held: GrantSet) -> GrantSet:
        reader = Grant(assignee=principal_of("carol"), target=held.grants[0].target, role="reader")
        ban = [
            Prohibition(
                assignee=principal_of("carol"), target=str(graph_iri(hide)), action=Action.READ
            )
        ]
        return GrantSet(grants=[*held.grants, reader], prohibitions=ban if hide else None)

    return edit
