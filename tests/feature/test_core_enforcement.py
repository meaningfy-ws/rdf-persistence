"""Steps of ``core_enforcement.feature``: access checked below every surface, with no route (rp-access).

One toy service on the fakes and one event loop per scenario. The library is set up through the toy's
routes (the scene); every act under test is a call of the kit, as code with no route would make it:
``caller_session``, a bus handler's unit of work, a collaboration, the system-reach ``session``.
"""

import asyncio
from collections.abc import Callable, Iterator
from uuid import UUID

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet, bootstrap
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    Prohibition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.messaging.services.bus_work import Work
from rdf_persistence.messaging.services.messagebus import command
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListRequest
from rdf_persistence.persistence.services.listing_query import items_of, total_of
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import Scene, use_roles
from tests.toy import ROLES, ShelveBooks, dune, graph_of
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService, principal_of

pytestmark = pytest.mark.spec(
    "rp-access",
    "Access is checked below every surface",
    "a handler acting for a reader cannot create",
)
SPEC_SCENARIOS = {
    "a handler acting for a reader cannot create": pytest.mark.spec(
        "rp-access",
        "Access is checked below every surface",
        "a handler acting for a reader cannot create",
    ),
    "a listing through a checked session": pytest.mark.spec(
        "rp-access", "Access is checked below every surface", "a listing through a checked session"
    ),
    "a cascade under a Prohibition": pytest.mark.spec(
        "rp-access", "Access is checked below every surface", "a cascade under a Prohibition"
    ),
    "a reviewer still comments": pytest.mark.spec(
        "rp-access", "Access is checked below every surface", "a reviewer still comments"
    ),
    "system reach": pytest.mark.spec(
        "rp-access", "Access is checked below every surface", "system reach"
    ),
    "a hidden book through a caller's session": pytest.mark.spec(
        "rp-aggregate-store",
        "find filters through references",
        "a hidden book through a caller's session",
    ),
    "a surface without a route": pytest.mark.spec(
        "rp-service-api",
        "Every surface reads and writes through a checked session",
        "a surface without a route",
    ),
    "the REST answers do not change": pytest.mark.spec(
        "rp-service-api",
        "Every surface reads and writes through a checked session",
        "the REST answers do not change",
    ),
}

scenarios("core_enforcement.feature")

MIA = "mia"
COMMENTER = RoleDefinition(  # not the toy's assignee-bound reviewer: it holds for the whole library
    role="commenter", level=RoleLevel.TENANT, actions=[Action.READ, Action.ANNOTATE]
)
NAME = r'"(?P<{}>[^"]+)"'


class World:
    """One service, its library, and what the scenario did to it."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.kit = self.service.kit
        self.iris: dict[str, str] = {"b1": self.scene.book_iri}
        self.counter = 10
        self.refusal: BaseException | None = None
        self.listed: list[str] = []
        self.total = 0
        self.found: list[str] = []
        self.read_ok = False
        self.codes: list[int] = []
        self.spans: Callable[[], tuple[ReadableSpan, ...]] = lambda: ()

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    @property
    def tenant_id(self) -> str:
        return self.scene.tenant_iri.rsplit("/", 1)[-1]

    def caller(self, who: str) -> VerifiedCaller:
        return VerifiedCaller(principal=principal_of(who), global_roles=None)

    def new_book_iri(self) -> str:
        self.counter += 1
        return f"{self.scene.tenant_iri}/books/{UUID(int=self.counter)}"

    async def post(self, path: str, body: dict) -> str:
        made = await self.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        return made.json()["id"]

    async def reshape(self, *grants: Grant, prohibitions: tuple[Prohibition, ...] = ()) -> None:
        """Add ``grants`` and ``prohibitions`` to what the library holds, as Ada."""
        held = await self.http.get(f"{self.scene.tenant}/grants", headers=self.scene.headers("ada"))
        body = GrantSet.model_validate(held.json())
        self.scene.access_etag = held.headers["etag"]
        self.scene.access_etag = await self.scene.set_grants(
            GrantSet(
                grants=[*(body.grants or []), *grants],
                prohibitions=[*(body.prohibitions or []), *prohibitions] or None,
            )
        )

    async def attempt(self, work) -> None:
        try:
            await work
        except Forbidden as refusal:
            self.refusal = refusal

    async def comment_as(self, who: str, book: str) -> str:
        authorised = await self.kit.require_principal(
            self.scene.tenant_iri, principal_of(who), Action.READ, agent=None
        )
        async with self.kit.collaboration(authorised) as collaboration:
            return await collaboration.comment(self.iris[book], "a note")

    async def stored_books(self) -> list[str]:
        async with self.kit.session(self.scene.tenant_iri, principal_of(ADA)) as session:
            return sorted(await session.find(Book))

    async def adds_a_book(self, session) -> None:
        unit = UnitOfWork(session, self.kit.mapper)
        unit.add(dune(self.new_book_iri()))
        await unit.commit()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


# --- given ---------------------------------------------------------------------------------------


@given(parsers.re(rf"a library with the book {NAME.format('name')}, made by Ada$"))
def _library(world: World, name: str) -> None:
    """The background: the scene already holds the book."""


@given("Rita is a reader of the library")
def _rita(world: World) -> None:
    """The scene already grants Rita ``reader``."""


@given(parsers.re(r'the books "b2" and "b3"$'))
def _more_books(world: World) -> None:
    for name in ("b2", "b3"):
        world.iris[name] = world.run(world.post("books", {**DUNE_BODY, "label": name}))


@given(
    parsers.re(
        rf"two books written by {NAME.format('author')}, {NAME.format('one')} and {NAME.format('two')}$"
    )
)
def _two_by_one_author(world: World, author: str, one: str, two: str) -> None:
    written_by = world.run(world.post("authors", {"label": author, "description": "An author."}))
    for name in (one, two):
        body = {**DUNE_BODY, "label": name, "written_by": written_by}
        world.iris[name] = world.run(world.post("books", body))


@given(
    parsers.re(rf"Ada may not (?P<action>read|delete) the (?:book|comment) {NAME.format('name')}$")
)
def _ada_barred(world: World, action: str, name: str) -> None:
    ban = Prohibition(
        assignee=principal_of(ADA),
        target=graph_of(world.iris[name]),
        action=Action(action),
    )
    world.run(world.reshape(prohibitions=(ban,)))


@given(parsers.re(rf"a comment {NAME.format('comment')} on the book {NAME.format('book')}$"))
def _comment(world: World, comment: str, book: str) -> None:
    annotate = Grant(
        assignee=principal_of(ADA), target=world.scene.tenant_iri, action=Action.ANNOTATE
    )
    world.run(world.reshape(annotate))
    world.iris[comment] = world.run(world.comment_as(ADA, book))


@given("Mia may read and comment in the library")
def _mia(world: World) -> None:
    use_roles(world.scene, [*load_role_definitions(ROLES), COMMENTER])
    commenter = Grant(assignee=principal_of(MIA), target=world.scene.tenant_iri, role="commenter")
    world.run(world.reshape(commenter))


# --- when ----------------------------------------------------------------------------------------


@when("a handler run for Rita adds a book")
def _handler_adds(world: World) -> None:
    async def add_a_book(cmd: Activity, work: Work) -> None:
        unit = work.unit_of_work()
        unit.add(dune(world.new_book_iri()))
        await unit.commit()

    bus = bootstrap(commands={ShelveBooks: add_a_book}, mapper=world.kit.mapper)

    async def handle() -> None:
        authorised = await world.kit.require_principal(
            world.scene.tenant_iri, principal_of(RITA), Action.READ, agent=None
        )
        async with world.kit.collaboration(authorised) as collaboration:
            await bus.handle(command(ShelveBooks), collaboration)

    world.run(world.attempt(handle()))


@when("code with no route opens a session for Rita and adds a book")
def _code_adds(world: World) -> None:
    async def add() -> None:
        async with world.kit.caller_session(world.caller(RITA), world.tenant_id) as session:
            await world.adds_a_book(session)

    world.run(world.attempt(add()))


@when("a session opened for Ada lists the books, one per page")
def _lists(world: World) -> None:
    async def list_pages() -> None:
        listings = world.kit.listings
        async with world.kit.caller_session(world.caller(ADA), world.tenant_id) as session:
            offset = 0
            while True:
                plan = listings.plan(
                    listings.served_root("Book"), ListRequest(limit=1, offset=offset)
                )
                answer = await session.page(plan)
                world.total = total_of(answer, plan)
                page = [str(iri) for iri, _ in items_of(answer, plan)]
                if not page:
                    return
                world.listed += page
                offset += 1

    world.run(list_pages())


@when(parsers.re(rf"a session opened for Ada removes the book {NAME.format('book')}$"))
def _removes(world: World, book: str) -> None:
    async def remove() -> None:
        async with world.kit.caller_session(
            world.caller(ADA), world.tenant_id, Action.DELETE
        ) as session:
            unit = UnitOfWork(session, world.kit.mapper)
            unit.remove(await unit.get(Book, world.iris[book]))
            await unit.commit()

    world.run(world.attempt(remove()))


@when(
    parsers.re(rf"Mia comments on the book {NAME.format('book')} through a session opened for her$")
)
def _mia_comments(world: World, book: str) -> None:
    async def comment() -> None:
        authorised = await world.kit.require_principal(
            world.scene.tenant_iri, principal_of(MIA), Action.ANNOTATE, agent=None
        )
        async with world.kit.collaboration(authorised) as collaboration:
            world.iris["comment"] = await collaboration.comment(world.iris[book], "well done")
            unit = UnitOfWork(collaboration.session, world.kit.mapper)
            unit.add(
                (await unit.get(Book, world.iris[book])).model_copy(update={"label": "Changed"})
            )
            await world.attempt(unit.commit())

    world.run(comment())


@when(parsers.re(rf"a session opened with no caller reads the book {NAME.format('book')}$"))
def _system_reads(world: World, spans: Callable[[], tuple[ReadableSpan, ...]], book: str) -> None:
    world.spans = (
        spans  # taken before the read: the fixture clears the finished spans when it is made
    )

    async def read() -> None:
        async with world.kit.session(world.scene.tenant_iri, principal_of(ADA)) as session:
            await session.get_graph(world.iris[book])
            world.read_ok = True

    world.run(read())


@when(parsers.re(rf"a session opened for Ada finds the books written by {NAME.format('author')}$"))
def _finds(world: World, author: str) -> None:
    async def find() -> None:
        async with world.kit.caller_session(world.caller(ADA), world.tenant_id) as session:
            world.found = sorted(await session.find(Book, **{"written_by.label": author}))

    world.run(find())


@when("Rita adds a book through the REST route")
def _rest_add(world: World) -> None:
    sent = world.run(
        world.http.post(
            f"{world.scene.tenant}/books", json=DUNE_BODY, headers=world.scene.headers(RITA)
        )
    )
    world.codes.append(sent.status_code)


@when("an outsider reads the library through the REST route")
def _rest_outsider(world: World) -> None:
    sent = world.run(world.http.get(world.scene.tenant, headers=world.scene.headers("omar")))
    world.codes.append(sent.status_code)


@when(parsers.re(rf"Ada deletes the book {NAME.format('book')} through the REST route$"))
def _rest_delete(world: World, book: str) -> None:
    sent = world.run(
        world.http.delete(
            world.scene.book,
            headers=world.scene.headers("ada", **{"If-Match": world.scene.book_etag}),
        )
    )
    world.codes.append(sent.status_code)


# --- then ----------------------------------------------------------------------------------------


@then("the commit is refused as forbidden")
def _refused(world: World) -> None:
    assert isinstance(world.refusal, Forbidden), "the commit raised Forbidden"


@then(parsers.re(rf"the library holds only the book {NAME.format('name')}$"))
def _only(world: World, name: str) -> None:
    assert world.run(world.stored_books()) == [world.iris[name]], "no book was stored"


@then(parsers.re(r'the pages hold "b2" and "b3" only$'))
def _pages(world: World) -> None:
    assert sorted(world.listed) == sorted([world.iris["b2"], world.iris["b3"]]), "b1 is not listed"


@then(parsers.parse("the total is {total:d}"))
def _total(world: World, total: int) -> None:
    assert world.total == total, "the total leaves out the hidden book"


@then(
    parsers.re(rf"the book {NAME.format('book')} and the comment {NAME.format('comment')} remain$")
)
def _remain(world: World, book: str, comment: str) -> None:
    async def read() -> None:
        async with world.kit.session(world.scene.tenant_iri, principal_of(ADA)) as session:
            await session.get_graph(world.iris[book])
            await session.get_graph(world.iris[comment])

    world.run(read())


@then("the comment is stored")
def _comment_stored(world: World) -> None:
    async def read() -> None:
        async with world.kit.session(world.scene.tenant_iri, principal_of(ADA)) as session:
            await session.get_graph(world.iris["comment"])

    world.run(read())


@then("a change of the book through the same session is refused as forbidden")
def _modify_refused(world: World) -> None:
    assert isinstance(world.refusal, Forbidden), "the modify raised Forbidden"


@then("the book is read")
def _was_read(world: World) -> None:
    assert world.read_ok, "the hidden book was read"


@then(parsers.re(rf"the session's trace names its reach {NAME.format('reach')}$"))
def _reach(world: World, reach: str) -> None:
    reaches = {
        s.attributes["rp.access.reach"] for s in world.spans() if "rp.access.reach" in s.attributes
    }
    assert reaches == {reach}, "the spans name one reach"


@then(parsers.re(rf"only the book {NAME.format('name')} is found$"))
def _only_found(world: World, name: str) -> None:
    assert world.found == [world.iris[name]], "the hidden book is not found"


@then("the answers are 403, 404 and 204")
def _answers(world: World) -> None:
    assert world.codes == [403, 404, 204], "the routes answer as before"
