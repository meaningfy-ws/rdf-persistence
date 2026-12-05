"""Steps of ``schema_sessions.feature`` (safe-defaults-and-green-nightly 1.6; rp-aggregate-store "the kit and
the factory agree").

The toy service on the fakes: a session of the kit and a session of ``open_schema_session`` on the same
tenant database are asked the same two things and judged by what they raise and what stays stored.
"""

import asyncio
from collections.abc import Awaitable
from contextlib import AbstractAsyncContextManager, AsyncExitStack

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import (
    InUse,
    KeyConflict,
    NotFound,
    Principal,
    Session,
    UnitOfWork,
    open_schema_session,
    service_view,
)
from tests.fixtures.library.domain.generated.books import Author
from tests.scene import Scene
from tests.toy import TOY_SCHEMA, dune, toy_mapper
from tests.toy_service import ToyService, principal_of

pytestmark = pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    "the kit and the factory agree",
)

scenarios("schema_sessions.feature")

ISBN = "978-0-441-17271-9"


class Run:
    """One toy service with a tenant, and the session a scenario opens on it."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.toy = ToyService()
        self.scene: Scene
        self.session: Session

    def go[T](self, work: Awaitable[T]) -> T:
        return self.runner.run(work)  # type: ignore[arg-type]

    async def start(self) -> None:
        await self.stack.enter_async_context(self.toy.app.router.lifespan_context(self.toy.app))
        http = await self.stack.enter_async_context(self.toy.client())
        self.scene = await Scene.set_up(self.toy, http)

    def opened(self, way: str) -> AbstractAsyncContextManager[Session]:
        tenant = self.scene.tenant_iri
        who = Principal(id=principal_of("ada"))
        if way == "through the service kit":
            return self.toy.kit.session(tenant, who.id)
        assert way == "with open_schema_session", way
        return open_schema_session(
            self.toy.store,
            service_view(TOY_SCHEMA),
            database=self.toy.kit.iris.resource_name(tenant),
            tenant_iri=tenant,
            principal=who,
        )

    def mint(self, kind: str, path: str) -> str:
        return str(self.toy.kit.iris.mint_aggregate(self.scene.tenant_iri, kind, path))

    def close(self) -> None:
        self.runner.run(self.stack.aclose())
        self.runner.close()


@pytest.fixture
def run():
    current = Run()
    yield current
    current.close()


@given("a tenant of the toy service")
def _tenant(run: Run) -> None:
    run.go(run.start())


@when(parsers.parse("a session is opened {way}"))
def _open(run: Run, way: str) -> None:
    async def enter() -> Session:
        return await run.stack.enter_async_context(run.opened(way))

    run.session = run.go(enter())


@then("a second book with the same ISBN is refused with a key conflict and is not stored")
def _duplicate_key(run: Run) -> None:
    first, second = run.mint("Book", "books"), run.mint("Book", "books")

    async def commit(iri: str) -> None:
        work = UnitOfWork(run.session, toy_mapper())
        work.add(dune(iri, isbn=ISBN))
        await work.commit()

    async def stored(iri: str) -> bool:
        try:
            await run.session.get_graph(iri)
        except NotFound:
            return False
        return True

    run.go(commit(first))
    with pytest.raises(KeyConflict):
        run.go(commit(second))
    assert not run.go(stored(second)), "the refused book is not stored"
    assert run.go(stored(first)), "the first book stays"


@then("the removal of an author a book refers to is refused as in use and the author stays")
def _referenced_removal(run: Run) -> None:
    author = run.mint("Author", "authors")

    async def seed() -> None:
        work = UnitOfWork(run.session, toy_mapper())
        work.add(Author(id=author, label="Frank"))
        await work.commit()
        work = UnitOfWork(run.session, toy_mapper())
        work.add(dune(run.mint("Book", "books"), chapters=0, written_by=author))
        await work.commit()

    async def remove() -> None:
        work = UnitOfWork(run.session, toy_mapper())
        work.remove(await work.get(Author, author))
        await work.commit()

    async def stays() -> Author:
        return await UnitOfWork(run.session, toy_mapper()).get(Author, author)

    run.go(seed())
    with pytest.raises(InUse):
        run.go(remove())
    assert run.go(stays()).id == author, "the author is still stored"
