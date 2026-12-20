"""The world and the steps ``collection_holder_class.feature`` and ``subclass_holders.feature`` share.

One toy service on the fakes, one event loop for the whole scenario. A special shelf is created through the
shelves' route, naming its type. Not a test file: both step modules register what it defines as their own
fixtures (``pytestbdd_*`` names and ``world``).
"""

import asyncio
import itertools
from collections.abc import Iterator
from uuid import UUID

import httpx
import pytest
from pytest_bdd import given, parsers, then, when

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import CollectionPage
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind, IdSpec, IriPolicy
from rdf_persistence.iris.services.iri_policy import draw_id
from tests.scene import Scene
from tests.toy_service import ToyService, body_of, dune_book, nesting_shelf

ADA = "ada"
ROUTE_OF = {"shelf": "shelves", "study shelf": "study-shelves"}


class World:
    """One service, its library and what the scenario has seen of it so far."""

    def __init__(self, iri_policy: IriPolicy | None = None) -> None:
        counter = itertools.count(1)

        def id_source(spec: IdSpec) -> str:
            if spec.kind == IdKind.UUID4:
                return str(UUID(int=next(counter)))
            return draw_id(spec)

        self.loop = asyncio.new_event_loop()
        self.service = ToyService(id_source=id_source, iri_policy=iri_policy)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.iris: dict[str, str] = {}
        self.answer: httpx.Response | None = None
        self.address: tuple[str | None, str | None] = (None, None)

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def restart(self, iri_policy: IriPolicy | None) -> None:
        """The same scenario's service, started again under ``iri_policy``, before it has seen anything."""
        self.close()
        self.__init__(iri_policy)  # type: ignore[misc]

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    async def make(self, route: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{route}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = str(made.json()["id"])

    async def get(self, path: str) -> httpx.Response:
        return await self.http.get(f"{self.scene.tenant}/{path}", headers=self.scene.headers(ADA))

    def id_of(self, name: str) -> str:
        return self.iris[name].rsplit("/", 1)[1]

    def read_at(self, name: str, path: str) -> httpx.Response:
        return self.run(self.get(f"{path}/{self.id_of(name)}"))


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


@given(parsers.parse('Ada has a library with the book "{name}"'))
def _book(world: World, name: str) -> None:
    world.run(world.make("books", name, body_of(dune_book(name))))


@given(parsers.parse('a {kind} "{name}" names the book "{book}"'))
def _names(world: World, kind: str, name: str, book: str) -> None:
    body = body_of(nesting_shelf(name, [world.iris[book]], nests=False))
    # a special shelf has no path of its own: it is created at the shelves' route, naming its type
    if kind == "special shelf":
        world.run(world.make("shelves", name, {**body, "type": "SpecialShelf"}))
    else:
        world.run(world.make(ROUTE_OF[kind], name, body))


@when(parsers.parse('Ada reads the collections of the book "{book}"'))
def _reads(world: World, book: str) -> None:
    world.answer = world.run(world.get(f"books/{world.id_of(book)}/collections"))


@then(parsers.parse('"{name}" is named a {cls}'))
def _named(world: World, name: str, cls: str) -> None:
    assert world.answer is not None, "the collections were read"
    assert world.answer.status_code == 200, world.answer.text
    page = CollectionPage.model_validate(world.answer.json())
    (item,) = [i for i in page.collections if i.collection == world.iris[name]]
    assert item.collection_class == cls, "its own kind"
    world.address = (item.collection_rp_path, item.collection_id)


@then(parsers.parse('"{name}" is read at {path}'))
def _read_at(world: World, name: str, path: str) -> None:
    assert world.address == (path, world.id_of(name)), "where the library serves it"


@then(parsers.parse('reading "{name}" there returns it'))
def _reading_returns_it(world: World, name: str) -> None:
    path, _ = world.address
    assert path is not None, "it has an address"
    answer = world.read_at(name, path)
    assert answer.status_code == 200, answer.text
    assert str(answer.json()["id"]) == world.iris[name], "the holder itself"
