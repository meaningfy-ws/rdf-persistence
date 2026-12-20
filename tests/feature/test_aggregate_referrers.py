"""Steps of ``aggregate_referrers.feature``: what refers to an aggregate, read over the generic API (rp-service-api).

One toy service on the fakes, one event loop for the whole scenario. Ada is the librarian of the library; Bob
is the toy scene's reader (``rita``), made unable to read what a step says. The ids are drawn in increasing
order, so the IRI order in which a page lists the referrers is the order the books were made in.
"""

import asyncio
import itertools
import re
from collections.abc import Iterator
from uuid import UUID

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import RDF, URIRef

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ReferrerPage
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind, IdSpec
from rdf_persistence.iris.services.iri_policy import draw_id
from rdf_persistence.schema.services import vocabulary as v
from tests.fixtures.library.domain.generated.books import StudyShelf
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of, toy_mapper
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of
from tests.unit.collaboration.collaboration_data import annotation

pytestmark = pytest.mark.spec("rp-service-api", "The router serves an aggregate's referrers")
SPEC_SCENARIOS = {
    "A holder stored with two types is listed once, as its most specific class": pytest.mark.spec(
        "rp-reverse-references",
        "A session lists the referrers of a resource",
        "a referrer stored with two types",
    ),
    "A holder the reader may not read is counted, never shown": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "a hidden referrer"
    ),
    "Each holder is named with what holds it and where to read it": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "a readable referrer"
    ),
    "Every page tells the same counts": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "pages keep their counts"
    ),
    "Something that is no author has no author's holders": pytest.mark.spec(
        "rp-service-api",
        "The router serves an aggregate's referrers",
        "no aggregate of the route's class",
    ),
    "The holders cannot be narrowed": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "a filter is refused"
    ),
}

scenarios("aggregate_referrers.feature")

ADA, BOB = "ada", "rita"  # Bob is the scene's reader
SHELF_TYPE = "https://example.org/ns/library#Shelf"  # the parent type of a StudyShelf


class World:
    """One service, its library and what the scenario has seen of it so far."""

    def __init__(self) -> None:
        counter = itertools.count(1)

        def id_source(spec: IdSpec) -> str:
            if spec.kind == IdKind.UUID4:
                return str(UUID(int=next(counter)))
            return draw_id(spec)

        self.loop = asyncio.new_event_loop()
        self.service = ToyService(id_source=id_source)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.iris: dict[str, str] = {}  # the name of an author or a book -> its IRI
        self.answer: httpx.Response | None = None

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    def who(self, name: str) -> str:
        return {"Ada": ADA, "Bob": BOB}[name]

    async def make(self, path: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def read(self, who: str, name: str, **query: str | int) -> httpx.Response:
        # a name the library never made is read as the id it is
        ident = self.iris[name].rsplit("/", 1)[1] if name in self.iris else name
        return await self.http.get(
            f"{self.scene.tenant}/authors/{ident}/referrers",
            params=query,
            headers=self.scene.headers(self.who(who)),
        )

    def page(self) -> ReferrerPage:
        assert self.answer is not None, "the referrers were read"
        assert self.answer.status_code == 200, self.answer.text
        return ReferrerPage.model_validate(self.answer.json())

    def listed(self) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri[item.referrer] for item in self.page().referrers]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def names_in(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


@given(parsers.parse('Ada has a library with the author "{name}"'))
def _author(world: World, name: str) -> None:
    body = {"label": "Herbert", "description": "An author."}
    world.run(world.make("authors", name, body))


@given(parsers.parse('the books {books} are written by "{author}"'))
def _books(world: World, books: str, author: str) -> None:
    for name in names_in(books):
        body = {**DUNE_BODY, "label": name, "written_by": world.iris[author]}
        world.run(world.make("books", name, body))


@given(parsers.parse('Bob may read the library but not the book "{name}"'))
def _bob_not_the_book(world: World, name: str) -> None:
    ban = Prohibition(
        assignee=principal_of(BOB), target=graph_of(world.iris[name]), action=Action.READ
    )
    world.run(everyone_has_a_role(world.scene, ban))


@given(parsers.parse('Ada comments on the author "{name}"'))
def _comment(world: World, name: str) -> None:
    kit = world.service.kit
    comment = str(kit.iris.mint_aggregate(world.scene.tenant_iri, "rp-comment", "rp-comments"))

    async def add() -> None:
        async with kit.session(world.scene.tenant_iri, ADA) as session:
            body = annotation(comment, (v.HAS_TARGET, URIRef(world.iris[name])))
            await session.add_graph(comment, body)

    world.run(add())


@given(parsers.parse('the book "{name}" is held by a shelf stored as a Shelf and a StudyShelf'))
def _shelf_of_two_types(world: World, name: str) -> None:
    iri = f"{world.scene.tenant_iri}/shelves/{UUID(int=900)}"
    shelf = StudyShelf(
        id=iri,
        label="Study",
        description="A shelf.",
        member_class="Book",
        has_part=[world.iris[name]],
    )
    parent = (URIRef(iri), RDF.type, URIRef(SHELF_TYPE))
    kit = world.service.kit

    async def add() -> None:
        async with kit.session(world.scene.tenant_iri, ADA) as session:
            await session.add_graph(iri, [parent, *toy_mapper().to_triples(shelf)])

    world.run(add())
    world.iris["the shelf"] = iri


@when(parsers.parse('{who} reads what refers to the book "{name}"'))
def _reads_book(world: World, who: str, name: str) -> None:
    ident = world.iris[name].rsplit("/", 1)[1]
    world.answer = world.run(
        world.http.get(
            f"{world.scene.tenant}/books/{ident}/referrers",
            headers=world.scene.headers(world.who(who)),
        )
    )


@then(parsers.parse('the shelf is listed once as a "{class_name}" read at "{path}"'))
def _shelf_listed(world: World, class_name: str, path: str) -> None:
    (item,) = world.page().referrers
    assert item.referrer == world.iris["the shelf"], "the shelf is the referrer"
    assert item.referrer_class == class_name, "its most specific class"
    assert item.referrer_rp_path == path, "the path of that class"


@when(parsers.parse('{who} reads what refers to the author "{name}"'))
def _reads(world: World, who: str, name: str) -> None:
    world.answer = world.run(world.read(who, name))


@when(
    parsers.parse(
        '{who} reads what refers to the author "{name}" with a page of {limit:d} from {offset:d}'
    )
)
def _reads_a_page(world: World, who: str, name: str, limit: int, offset: int) -> None:
    world.answer = world.run(world.read(who, name, limit=limit, offset=offset))


@when(parsers.parse('{who} reads what refers to the author "{name}" narrowed to the slot "{slot}"'))
def _reads_narrowed(world: World, who: str, name: str, slot: str) -> None:
    world.answer = world.run(world.read(who, name, slot=slot))


@then(parsers.re(r"(?:she|he) gets (?P<things>(?!.*each holding)the books? .*|no book)"))
def _gets(world: World, things: str) -> None:
    wanted = sorted(names_in(things), key=lambda name: world.iris[name])
    assert world.listed() == wanted, "the page lists these books, by IRI"


@then(parsers.parse('she gets the books {books}, each holding it by "{slot}"'))
def _gets_all_holding(world: World, books: str, slot: str) -> None:
    wanted = sorted(names_in(books), key=lambda name: world.iris[name])
    assert world.listed() == wanted, "the page lists these books, by IRI"
    for item in world.page().referrers:
        assert (item.referrer_class, item.referrer_slot) == ("Book", slot), "what holds it"


@then("each names where the book is read")
def _where(world: World) -> None:
    for item in world.page().referrers:
        assert (item.referrer_rp_path, item.referrer_id) == (
            "books",
            item.referrer.rsplit("/", 1)[1],
        ), "the path and id the book is served at"


@then(parsers.parse("the total is {total:d} and the hidden count is {hidden:d}"))
def _total_and_hidden(world: World, total: int, hidden: int) -> None:
    page = world.page()
    assert page.total == total, "the total counts the readable referrers"
    assert page.hidden_count == hidden, "the hidden count is the referrers the reader may not read"


@then(parsers.parse("the hidden count is {hidden:d}"))
def _hidden(world: World, hidden: int) -> None:
    assert world.page().hidden_count == hidden, "the hidden referrer is counted"


@then(parsers.parse('the book "{name}" is nowhere in the answer'))
def _nowhere(world: World, name: str) -> None:
    assert world.answer is not None, "the referrers were read"
    assert world.iris[name] not in world.answer.text, "its IRI is nowhere in the answer"


@then("the answer is not found")
def _not_found(world: World) -> None:
    assert world.answer is not None, "the referrers were read"
    assert_problem(world.answer, 404, "not-found")


@then("the answer is a bad query")
def _bad_query(world: World) -> None:
    assert world.answer is not None, "the referrers were read"
    assert_problem(world.answer, 400, "bad-query")
