"""The world ``testkit_faults.feature`` and ``confirm_stored_write.feature`` share: the toy service with
its lifespan entered, so that the relay runs. Not a test file: each step module registers its own steps.
"""

import asyncio
import contextlib
from contextlib import AsyncExitStack
from functools import partial

import httpx

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import wait_until_async
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY, ToyService

RUNS = 20  # RISK-5: one pass could be right by luck
RELAY_TIMEOUT = 5.0  # seconds the woken relay has to mark the activities after the block


class Faults:
    """One scenario: the toy service with its lifespan entered, a tenant with a book, and what the steps saw."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.stack = AsyncExitStack()
        self.scene: Scene
        self.answers: list[httpx.Response] = []
        self.unrelayed: list[str] = []

    def run(self, work):
        return self.loop.run_until_complete(work)

    def close(self) -> None:
        self.run(self.stack.aclose())
        self.loop.close()

    @property
    def kit(self):
        return self.scene.service.kit

    async def open(self) -> None:
        service = ToyService()
        await self.stack.enter_async_context(service.app.router.lifespan_context(service.app))
        http = await self.stack.enter_async_context(service.client())
        self.scene = await Scene.set_up(service, http)

    async def pending(self) -> set[str]:
        """The activities of the tenant that wait to be relayed."""
        tenancy = self.kit.tenancy
        async with tenancy.tenant_session(self.scene.tenant_iri, tenancy.toolkit) as session:
            return {iri for iri, _ in await session.outbox.pending_activities()}

    async def relayed(self, activity: str) -> bool:
        """Whether the activity carries a ``relayed_at``."""
        tenant = self.scene.tenant_iri
        graph = self.kit.iris.provenance(tenant)
        answer = await self.scene.service.store.query(
            self.kit.tenancy.database_of(tenant),
            f"ASK {{ GRAPH <{graph}> {{ <{activity}> <{v.RELAYED_AT}> ?at }} }}",
        )
        return bool(answer.askAnswer)

    async def all_relayed(self, activities: set[str]) -> bool:
        return all([await self.relayed(a) for a in activities])

    async def post_book(self, label: str) -> httpx.Response:
        scene = self.scene
        return await scene.http.post(
            f"{scene.tenant}/books", json={**DUNE_BODY, "label": label}, headers=scene.headers(ADA)
        )

    async def aim_a_fault(self) -> None:
        store = self.scene.service.store
        for run in range(RUNS):
            async with self.kit.relay.paused():
                before = await self.pending()
                committed = await self.post_book(f"Commit {run}")
                assert committed.status_code == 201, committed.text
                activities = (await self.pending()) - before
                assert activities, f"run {run}: the commit's activity is still pending"
                store.on("update", StoreUnavailable("down"))
                self.answers.append(await self.post_book(f"Fault {run}"))
            # the woken relay runs the round the block kept out; wait for it, never run it by hand
            with contextlib.suppress(TimeoutError):  # a relay that never runs shows in `unrelayed`
                await wait_until_async(
                    partial(self.all_relayed, activities),
                    f"run {run}: the relay marks every activity",
                    timeout=RELAY_TIMEOUT,
                )
            self.unrelayed += [a for a in activities if not await self.relayed(a)]

    async def plant_a_change(self) -> None:
        """Each run: arm a replacement by ada after the read, read the book, replace it at the version read."""
        scene = self.scene
        store = scene.service.store
        current = scene.book_etag  # the version the stored book is at; the callback moves it on

        for run in range(RUNS):

            async def other_user(run: int = run) -> None:
                nonlocal current
                moved = await scene.http.put(
                    scene.book,
                    json={**DUNE_BODY, "label": f"Planted {run}"},
                    headers=scene.headers(ADA, **{"If-Match": current}),
                )
                assert moved.status_code == 200, f"run {run}: the planted change: {moved.text}"
                current = moved.headers["etag"]

            async with self.kit.relay.paused():
                store.after_read(scene.book_iri, other_user)
                read = await scene.http.get(scene.book, headers=scene.headers(ADA))
                assert read.status_code == 200, read.text
                self.answers.append(
                    await scene.http.put(
                        scene.book,
                        json={**DUNE_BODY, "label": f"Late {run}"},
                        headers=scene.headers(ADA, **{"If-Match": read.headers["etag"]}),
                    )
                )

    async def replace_twice(self) -> None:
        scene = self.scene
        store = scene.service.store

        def put(label: str):
            return scene.http.put(
                scene.book,
                json={**DUNE_BODY, "label": label},
                headers=scene.headers(ADA, **{"If-Match": scene.book_etag}),
            )

        async with self.kit.relay.paused(), store.hold("update", until=2):
            self.answers = list(await asyncio.gather(put("Dune A"), put("Dune B")))
