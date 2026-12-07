"""Steps of ``event_stream_access.feature``: deletes and revoked grants on the events route (enforcement-in-the-core 3.3).

The route runs on the toy service; the clock of the revoked-grant scenario is a fake, nothing sleeps.
"""

import asyncio
from contextlib import AsyncExitStack
from datetime import UTC, datetime, timedelta

import pytest
from pytest_bdd import given, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.provenance.domain.generated.rp_provenance import Remove
from rdf_persistence.testkit import OpenedStream, open_event_stream
from tests.events_follow import (
    FOLLOW_TIMEOUT,
    another_book,
    drained,
    events_of,
    listening,
    mount,
    replace,
    reshape_grants,
    short_times,
    with_carol,
)
from tests.scene import Scene
from tests.toy_service import ToyService, principal_of

pytestmark = pytest.mark.spec("rp-events", "Server-sent events respect access")

scenarios("event_stream_access.feature")

TTL = 1.0


class Following:
    """One scenario: a toy tenant, a follower's stream and what it heard."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.stack = AsyncExitStack()
        self.scene: Scene
        self.pending: asyncio.Future | None = None
        self.now = [datetime.now(UTC)]
        self.prefix = "/fast"
        self.other_iri = self.other = self.other_etag = ""

    def run(self, work):
        return self.loop.run_until_complete(work)

    def close(self) -> None:
        if self.pending is not None:
            self.pending.cancel()
            self.run(asyncio.gather(self.pending, return_exceptions=True))
        self.run(self.stack.aclose())
        self.loop.close()

    async def open(self, **sse) -> None:
        service = ToyService()
        await self.stack.enter_async_context(service.app.router.lifespan_context(service.app))
        http = await self.stack.enter_async_context(service.client())
        mount(service, self.prefix, sse=short_times(**sse), clock=lambda: self.now[0])
        self.scene = await Scene.set_up(service, http)
        await service.kit.relay.run_once()  # a follower hears only what follows

    async def start(self, who: str, events: int) -> None:
        scene = self.scene
        self.pending = asyncio.ensure_future(
            open_event_stream(
                scene.service.app,
                events_of(scene, self.prefix),
                headers=scene.headers(who),
                events=events,
                timeout=FOLLOW_TIMEOUT,
            )
        )
        await listening(scene.service.kit.hub, scene.tenant_iri)

    async def opened(self) -> OpenedStream:
        assert self.pending is not None, "a stream was started"
        return await self.pending

    async def delete_book(self) -> None:
        scene = self.scene
        response = await scene.http.delete(
            scene.book, headers=scene.headers("ada", **{"If-Match": scene.book_etag})
        )
        assert response.status_code == 204, response.text
        await scene.service.kit.relay.run_once()
        # the sentinel: visible to every follower, committed after the delete
        await replace(scene, self.other, self.other_etag, "Sentinel")


@pytest.fixture
def following():
    made = Following()
    yield made
    made.close()


@given("a reader following the tenant's events")
def _reader(following):
    async def go():
        await following.open()
        following.other_iri, following.other, following.other_etag = await another_book(
            following.scene
        )
        await following.start("rita", events=2)

    following.run(go())


@given("a reader with a Prohibition of read on one book, following the tenant's events")
def _barred_reader(following):
    async def go():
        await following.open()
        scene = following.scene
        following.other_iri, following.other, following.other_etag = await another_book(scene)
        await reshape_grants(scene, with_carol(hide=scene.book_iri))
        await following.start("carol", events=1)

    following.run(go())


@when("an editor deletes a book the reader may read")
@when("an editor deletes that book")
def _delete(following):
    following.run(following.delete_book())


@then("the reader receives the delete with the book's IRI and none of its title or other values")
def _delete_heard(following):
    gone, _sentinel = following.run(following.opened()).events
    removed = Remove.model_validate_json(gone.data)
    assert [i.entity for i in removed.invalidations] == [following.scene.book_iri], (
        "the delete names the book's IRI"
    )
    for value in ("Dune", "A planet.", "Herbert"):
        assert value.lower() not in gone.data.lower(), f"no value of the deleted book: {value!r}"


@then("the reader receives no event of it")
def _delete_not_heard(following):
    [event] = following.run(following.opened()).events
    assert event.event == "Replace", "the first event is the sentinel: the delete did not come"


@given("a reader following the tenant's events, and access_ttl_seconds of 1")
def _ttl_reader(following):
    async def go():
        await following.open(access_ttl_seconds=TTL)
        await reshape_grants(following.scene, with_carol())
        await following.start("carol", events=2)  # more than comes

    following.run(go())


@when(
    "a book is replaced, then its grant is removed and, 2 seconds later, a book is replaced again"
)
def _revoked_then_replaced(following):
    async def go():
        scene = following.scene

        def without_carol(held: GrantSet) -> GrantSet:
            keep = [g for g in held.grants or [] if g.assignee != principal_of("carol")]
            return GrantSet(grants=keep, prohibitions=None)

        # the positive control: while the grant holds, the follower hears a replace
        etag = await replace(scene, scene.book, scene.book_etag, "Heard")
        await drained(scene.service.kit.hub, scene.tenant_iri)  # taken before the revoke
        await reshape_grants(scene, without_carol)
        following.now[0] += timedelta(seconds=TTL + 1)
        await replace(scene, scene.book, etag, "Not heard")
        await drained(scene.service.kit.hub, scene.tenant_iri)

    following.run(go())


@then("the reader receives the first replace and no event of the second")
def _replace_not_heard(following):
    events = following.run(following.opened()).events
    assert [e.event for e in events] == ["Replace"], (
        "the replace before the revoke is heard, the one after ttl + 1 s is not"
    )
