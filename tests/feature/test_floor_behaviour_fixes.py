"""Steps of ``floor_behaviour_fixes.feature``: behaviour left under the review floors (floor-behaviour-fixes).

Three groups, one per spec delta under ``openspec/changes/floor-behaviour-fixes/specs/``: the refusal classes a
consumer registers (rp-service-api), a member-class change over nesting shelves (rp-reference-collections), and
a root added in the commit that removes the author it links to (rp-reverse-references). Everything runs on the
fakes, on one event loop per scenario.

Each scenario binding below names its spec scenario in its docstring.
"""

import asyncio
from collections.abc import Iterator
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from enum import Enum
from typing import Any

import pytest
from pydantic import create_model
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import RDF, URIRef

from rdf_persistence import Conflict, InUse
from rdf_persistence.api import Problem
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import BOOK_CLASS, TENANT, WRITTEN_BY, author_iri, book_iri, shelf_iri
from tests.toy_service import ToyService
from tests.unit.collaboration.collaboration_data import (
    a_shelf,
    everything_said,
    guards,
    nesting,
    replace,
    replace_in,
    save,
)
from tests.unit.persistence.referrer_helpers import StubRefusal, author, opened, stored

pytestmark = pytest.mark.spec(
    "rp-reference-collections",
    "A collection may nest collections of its own kind",
    "a member-class change in the transaction that frees it",
)
SPEC_SCENARIOS = {
    "A consumer registers two refusal classes that bring a definition named Status": pytest.mark.spec(
        "rp-service-api",
        "A consumer rule refuses a write with its own problem",
        "two registered classes share an equal definition",
        part=True,
    ),
    "A refusal class takes a name FastAPI already uses": pytest.mark.spec(
        "rp-service-api",
        "A consumer rule refuses a write with its own problem",
        "a name FastAPI uses",
    ),
    "A root added in the commit that removes the author it links to": pytest.mark.spec(
        "rp-reverse-references",
        "A class may refuse deletion while referenced",
        "an untyped root added in the same commit",
        part=True,
    ),
    "A shelf no one nests changes its member class": pytest.mark.spec(
        "rp-reference-collections",
        "A collection may nest collections of its own kind",
        "a member-class change with no holder",
    ),
    "A shelf's member class changes while another save nests it": pytest.mark.spec(
        "rp-reference-collections",
        "A collection may nest collections of its own kind",
        "a member-class change races a new holder",
    ),
}

scenarios("floor_behaviour_fixes.feature")

COMPONENT = "#/components/schemas/"
S, P = shelf_iri(1), shelf_iri(2)
A, ROOT = author_iri(1), book_iri(3)


class World:
    """One event loop, the stores and sessions of a scenario, and what it has seen so far."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.store = FakeStore()
        # refusal classes (rp-service-api)
        self.classes: list[type[Problem]] = []
        self.document: dict[str, Any] | None = None
        self.start_error: ValueError | None = None
        # nesting shelves (rp-reference-collections)
        self.ada: Session
        self.bob: Session
        self.ada_work: AbstractAsyncContextManager | None = None
        self.bob_edit: Any = None
        self.refused: Conflict | None = None
        # the removal (rp-reverse-references)
        self.removals = StubRefusal()
        self.session: Session
        self.version = ""
        self.in_use: InUse | None = None
        self.applied = False

    def go[T](self, work) -> T:
        return self.runner.run(work)

    def close(self) -> None:
        self.go(self.stack.aclose())
        self.runner.close()

    async def open_shelves(self) -> None:
        self.ada = await self.stack.enter_async_context(
            fake_session(self.store, tenant_iri=TENANT, guards=guards())
        )
        self.bob = await self.stack.enter_async_context(
            fake_session(self.store, tenant_iri=TENANT, guards=guards())
        )

    async def member_class(self, iri: str) -> set[str]:
        values = await self.bob.root_values(iri, [v.MEMBER_CLASS])
        return {str(c) for c in values[v.MEMBER_CLASS]}


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def problem_bringing(name: str, definition: str, values: tuple[str, ...]) -> type[Problem]:
    """A test-only refusal class named ``name`` whose definitions hold an enum ``definition``."""
    enum = Enum(definition, {value: value for value in values})
    return create_model(name, __base__=Problem, kind=(enum, ...))


# --- rp-service-api: "two registered classes share an equal definition" and "a name FastAPI uses" ----


@given(
    parsers.parse('a refusal class "{name}" whose definitions hold Status as one of {values}'),
)
def _refusal_class(world: World, name: str, values: str) -> None:
    world.classes.append(problem_bringing(name, "Status", tuple(values.split(", "))))


@given(parsers.parse('a refusal class named "{name}"'))
def _named_class(world: World, name: str) -> None:
    world.classes.append(problem_bringing(name, "Status", ("x",)))


@when("the service starts")
def _service_starts(world: World) -> None:
    try:
        world.document = ToyService(refusal_problems=world.classes).app.openapi()
    except ValueError as refused:
        world.start_error = refused


@then("the start-up succeeds and lists Status once")
def _lists_once(world: World) -> None:
    """rp-service-api: two registered classes share an equal definition."""
    assert world.start_error is None, f"the service started: {world.start_error}"
    assert world.document is not None, "the service has an API document"
    schemas = world.document["components"]["schemas"]
    assert schemas["Status"]["enum"] == ["x"], "Status is a component, once"
    for each in world.classes:
        ref = schemas[each.__name__]["properties"]["kind"]
        assert ref == {"$ref": f"{COMPONENT}Status"}, f"{each.__name__} refers to Status"


@then("the start-up is refused, naming Status and Second")
def _refused_naming_status(world: World) -> None:
    """rp-service-api: two registered classes bring different bodies for one definition."""
    assert world.start_error is not None, "the start-up was refused"
    assert "Status" in str(world.start_error), "the definition is named"
    assert "Second" in str(world.start_error), "the second class is named"


@then(parsers.parse('the start-up is refused, naming "{name}"'))
def _refused_naming(world: World, name: str) -> None:
    """rp-service-api: a name FastAPI uses."""
    assert world.start_error is not None, "the start-up was refused"
    assert name in str(world.start_error), f"{name} is named"


# --- rp-reference-collections: member-class changes ------------------------------------------------


@given("a shelf S of books that no nesting shelf holds")
def _free_shelf(world: World) -> None:
    world.go(world.open_shelves())
    world.go(save(world.ada, a_shelf(S)))


@given("a shelf S of books that nesting shelf P holds")
def _held_shelf(world: World) -> None:
    world.go(world.open_shelves())
    world.go(save(world.ada, a_shelf(S)))
    world.go(save(world.ada, nesting(P, S)))


@given("Ada reads S to change its member class to authors")
def _ada_reads(world: World) -> None:
    """Ada's transaction collects the replacement, so the holders it saw are the ones it relies on."""
    world.ada_work = world.ada.transaction()
    work = world.go(world.ada_work.__aenter__())
    world.go(replace_in(world.ada, work, a_shelf(S, member_class="Author")))


@given("Bob reads nesting shelf P to make it hold S")
def _bob_reads(world: World) -> None:
    world.go(save(world.bob, nesting(P)))
    world.bob_edit = nesting(P, S)


@when("Bob saves P first")
def _bob_saves(world: World) -> None:
    world.go(replace(world.bob, world.bob_edit))


@when("Ada then saves S")
def _ada_saves(world: World) -> None:
    assert world.ada_work is not None, "Ada read S"
    try:
        world.go(world.ada_work.__aexit__(None, None, None))
    except Conflict as refused:
        world.refused = refused


@then("Ada's save is refused as a conflict that does not name P")
def _conflict_unnamed(world: World) -> None:
    """rp-reference-collections: a member-class change races a new holder."""
    assert world.refused is not None, "Ada's save was refused as a conflict"
    assert P not in everything_said(world.refused), "the holder may be hidden from the saver"
    assert P not in world.refused.iris, "no root is named"


@then("S still holds books")
def _still_books(world: World) -> None:
    assert world.go(world.member_class(S)) == {"Book"}, "S keeps its member class"


@when("Ada saves S with member class authors")
def _ada_changes(world: World) -> None:
    world.go(replace(world.ada, a_shelf(S, member_class="Author")))


@then("S holds authors")
def _holds_authors(world: World) -> None:
    """rp-reference-collections: a member-class change with no holder."""
    assert world.go(world.member_class(S)) == {"Author"}, "the change was stored"


@when("one transaction saves P without S and then S with member class authors")
def _frees_and_changes(world: World) -> None:
    world.go(replace(world.ada, nesting(P), a_shelf(S, member_class="Author")))


@then("both saves are stored")
def _both_stored(world: World) -> None:
    """rp-reference-collections: a member-class change in the transaction that frees it."""
    assert world.go(world.member_class(S)) == {"Author"}, "S changed its member class"
    held = world.go(world.bob.root_values(P, [v.HAS_PART]))[v.HAS_PART]
    assert not held, "P no longer holds S"


# --- rp-reverse-references: a root added in the commit that removes the author -----------------------


@given("authors may not be deleted while referred to")
def _refusing_session(world: World) -> None:
    world.go(world.store.create_dataset(FAKE_DATABASE))
    world.session = world.go(world.stack.enter_async_context(opened(world.store, world.removals)))


@given("a stored author A")
def _stored_author(world: World) -> None:
    world.version = world.go(world.session.add_graph(A, author(A)))


@when(parsers.parse("one transaction removes A and adds {root} linking to A"))
def _removes_and_adds(world: World, root: str) -> None:
    typed = root == "a book"
    triples = [(URIRef(ROOT), WRITTEN_BY, URIRef(A))]
    if typed:
        triples.insert(0, (URIRef(ROOT), RDF.type, BOOK_CLASS))

    async def commit() -> None:
        async with world.session.transaction() as work:
            await work.add_graph(ROOT, triples)
            await work.remove(A, world.version)

    try:
        world.go(commit())
        world.applied = True
    except InUse as refused:
        world.in_use = refused


@then("the commit is applied")
def _applied(world: World) -> None:
    """rp-reverse-references: an untyped root added in the same commit."""
    assert world.applied, "the commit was applied"
    assert not world.go(stored(world.session, A)), "the author is removed"
    assert world.go(stored(world.session, ROOT)), "the untyped root is added"


@then("the commit is refused as in use, naming A")
def _in_use(world: World) -> None:
    """rp-reverse-references: a typed root added in the same commit still refuses."""
    assert world.in_use is not None, "the commit was refused as in use"
    assert world.in_use.iris == (A,), "the author is named"
    assert world.go(stored(world.session, A)), "nothing was deleted"
