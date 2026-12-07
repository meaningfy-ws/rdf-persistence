"""Steps of ``protected_slots_write.feature``: a write keeps hidden slots and refuses frozen ones (rp-access).

The world, the library and the first steps are those of ``protected_slots_read.feature``
(``test_protected_slots_read``), registered here as this module's own fixtures. Every replace runs twice:
over REST, and through ``kit.caller_session`` (read the caller's view, ``completed``, ``replace_graph``).
The handler case works through a unit of work on a caller's session, which never calls ``completed``.
"""

from collections.abc import Awaitable

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import DCTERMS, RDF, XSD, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence import GrantSet
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Grant
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.messaging.services.messagebus import Work
from tests.feature import test_protected_slots_read as read
from tests.feature.test_protected_slots_read import NOTE_TYPE, World
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import grant_role
from tests.toy import graph_of
from tests.toy_service import principal_of

SPEC = ("rp-access", "Writes keep hidden slots and refuse changes to frozen ones")
SPEC_SCENARIOS = {
    "A replace without a hidden slot keeps it": pytest.mark.spec(
        *SPEC, "a replace without the hidden slot keeps it"
    ),
    "A caller without access changes a protected slot": pytest.mark.spec(
        *SPEC, "a caller without access changes a protected slot"
    ),
    "A handler drops a hidden slot": pytest.mark.spec(*SPEC, "a handler drops a hidden slot"),
}

scenarios("protected_slots_write.feature")

# the steps and fixtures of the read feature, registered as this module's own
globals().update({name: obj for name, obj in vars(read).items() if name.startswith("pytestbdd_")})
worlds = read.worlds

PUBLISHED = DCTERMS.issued  # Book.published
NOTES = URIRef("https://example.org/ns/library#note")  # Chapter.notes
CORA = "cora"
WHO = {**read.WHO, "Cora": CORA}
FORBIDDEN = 403
ACCEPTED = (200, 204)


class Written:
    """The status the last write got: a REST status, or 403 when the checked session raised ``Forbidden``."""

    def __init__(self) -> None:
        self.status = 0
        self.before: Graph | None = None  # the stored book before the write


@pytest.fixture
def written() -> Written:
    return Written()


def stored_book(world: World) -> Graph:
    """The stored book as Ada reads it: the whole graph, hidden slots and tracking statements."""
    return Graph().parse(data=world.run(world.rest("Ada", "the book as Turtle")), format="turtle")


def hidden_slots_of(book: Graph) -> Graph:
    """The ``published`` statements, the chapter links to notes and the notes themselves."""
    notes = set(book.subjects(RDF.type, NOTE_TYPE))
    slots = Graph()
    for s, p, o in book:
        if p in (PUBLISHED, NOTES) or s in notes:
            slots.add((s, p, o))
    return slots


def write(world: World, written: Written, replace: Awaitable[int]) -> None:
    """Record the stored book, then run the write and keep its status."""
    written.before = stored_book(world)
    written.status = world.run(replace)


def caller_of(who: str) -> VerifiedCaller:
    return VerifiedCaller(principal=principal_of(WHO[who]), global_roles=None)


async def rest_replace(world: World, who: str, published: str | None) -> int:
    """GET the book as ``who`` sees it, then PUT it back with ``published`` set to the given value or left out."""
    headers, path = world.scene.headers(WHO[who]), world.path_of("books", "b1")
    got = await world.http.get(path, headers={**headers, "Accept": JSON})
    assert got.status_code == 200, f"the read before the replace answered {got.status_code}"
    body = got.json()
    body.pop("published", None)
    if published is not None:
        body["published"] = published
    put = await world.http.put(
        path, json=body, headers={**headers, "If-Match": got.headers["etag"]}
    )
    assert put.status_code in (*ACCEPTED, FORBIDDEN), (
        f"the replace answered {put.status_code}: {put.text}"
    )
    return put.status_code


async def session_replace(world: World, who: str, published: str | None) -> int:
    """The same replace through the caller's session: its view, ``completed``, then ``replace_graph``."""
    iri = world.iris["b1"]
    try:
        async with world.kit.caller_session(caller_of(who), world.tenant_id) as session:
            graph, _, version = await session.get_graph(iri)
            body = Graph()
            body += graph
            body.remove((None, PUBLISHED, None))
            if published is not None:
                body.add((URIRef(iri), PUBLISHED, Literal(published, datatype=XSD.date)))
            await session.replace_graph(iri, await session.completed(iri, body), version)
    except Forbidden:
        return FORBIDDEN
    return 200


async def handler_replace(world: World, who: str) -> int:
    """A handler's unit of work on the caller's session: the book as the caller sees it, relabelled, committed."""
    try:
        async with world.kit.caller_session(caller_of(who), world.tenant_id) as session:
            unit = Work(session, None, mapper=world.kit.mapper).unit_of_work()
            book = await unit.get(Book, world.iris["b1"])
            unit.add(book.model_copy(update={"label": "Dune, revised"}))
            await unit.commit()
    except Forbidden:
        return FORBIDDEN
    return 200


# --- given ---------------------------------------------------------------------------------------


@given(parsers.re(r'Rita is the editor of the book "b1"$'))
def _editor(world: World) -> None:
    async def grant() -> None:
        held = await world.http.get(
            f"{world.scene.tenant}/grants", headers=world.scene.headers("ada")
        )
        body = GrantSet.model_validate(held.json())
        editor = Grant(
            assignee=principal_of("rita"), target=graph_of(world.iris["b1"]), role="editor"
        )
        world.scene.access_etag = await world.scene.set_grants(
            GrantSet(grants=[*(body.grants or []), editor], prohibitions=body.prohibitions)
        )

    world.run(grant())


@given(parsers.re(r"Cora is a cataloguer of the library$"))
def _cataloguer(world: World) -> None:
    world.run(grant_role(world.scene, CORA, "cataloguer"))


# --- when ----------------------------------------------------------------------------------------

SURFACE = r"(?P<surface>REST|a checked session)"


@when(
    parsers.re(rf'(?P<who>Rita|Cora) replaces the book "b1" without published through {SURFACE}$')
)
def _replaces_without(world: World, written: Written, who: str, surface: str) -> None:
    replace = rest_replace if surface == "REST" else session_replace
    write(world, written, replace(world, who, None))


@when(
    parsers.re(
        rf'(?P<who>Rita|Cora) replaces the book "b1" with published "(?P<day>[^"]+)" through {SURFACE}$'
    )
)
def _replaces_with(world: World, written: Written, who: str, day: str, surface: str) -> None:
    replace = rest_replace if surface == "REST" else session_replace
    write(world, written, replace(world, who, day))


@when(
    parsers.re(
        r'a handler for (?P<who>Rita) replaces the book "b1" through a unit of work without completing it$'
    )
)
def _handler(world: World, written: Written, who: str) -> None:
    write(world, written, handler_replace(world, who))


# --- then ----------------------------------------------------------------------------------------


@then(parsers.re(r"the write is (?P<outcome>accepted|refused)$"))
def _outcome(written: Written, outcome: str) -> None:
    expected = ACCEPTED if outcome == "accepted" else (FORBIDDEN,)
    assert written.status in expected, f"the write was {outcome}: its status is {written.status}"


@then(parsers.re(r"the stored book is unchanged$"))
def _unchanged(world: World, written: Written) -> None:
    after = stored_book(world)
    assert written.before is not None, "the book was recorded"
    assert len(written.before) > 0, "the recorded book holds statements"
    assert isomorphic(after, written.before), (
        "the stored book differs from the book before the write"
    )


@then(parsers.re(r"the stored published and notes are unchanged$"))
def _slots_unchanged(world: World, written: Written) -> None:
    assert written.before is not None, "the book was recorded"
    before, after = hidden_slots_of(written.before), hidden_slots_of(stored_book(world))
    assert len(before) > 0, "the book holds published and notes to compare"
    assert isomorphic(after, before), "the stored published or notes differ from before the write"
