"""Steps of ``write_transactions.feature``: several aggregates written in one transaction (rp-service-api, PD-11, PD-13).

One toy service on the fakes, one event loop for the whole scenario. Ada is the tenant's librarian; Bob reads the
tenant and may modify only what a step grants him. The versions a name was read at are kept, so a step can send
an old one. The change numbers of the feature are the ``Operation-Index`` of the answer.
"""

import asyncio
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    InUseProblem,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from tests.events_follow import reshape_grants
from tests.scene import Scene
from tests.toy_service import (
    DUNE_BODY,
    ToyService,
    assert_problem,
    body_of,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.cascade_shelves import AUTHOR_BODY, SHELF_BODY, Shelves

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "a book moves between two shelves",
)
SPEC_SCENARIOS = {
    "An invalid new book stops the others": pytest.mark.spec(
        "rp-service-api",
        "Several aggregates are written in one transaction",
        "an invalid body in one operation",
    ),
    "One refused change stops every change": pytest.mark.spec(
        "rp-service-api",
        "Several aggregates are written in one transaction",
        "one stale version refuses all",
        part=True,
    ),
    "Removing from holders and deleting is two steps": pytest.mark.spec(
        "rp-service-api",
        "Several aggregates are written in one transaction",
        "unlink and delete in one batch",
        part=True,
    ),
    "The same shelf cannot be changed twice at once": pytest.mark.spec(
        "rp-service-api", "Several aggregates are written in one transaction", "one aggregate twice"
    ),
    "Too many changes at once are refused whole": pytest.mark.spec(
        "rp-service-api", "Several aggregates are written in one transaction", "too many operations"
    ),
    "Two changes that together make a cycle are refused": pytest.mark.spec(
        "rp-service-api",
        "Several aggregates are written in one transaction",
        "a cycle made across two operations",
    ),
}

scenarios("write_transactions.feature")

POST, PUT, DELETE = WriteMethod.POST, WriteMethod.PUT, WriteMethod.DELETE
INDEX = "operation-index"
# What an answer is: (status, problem slug).
ANSWERS = {
    "a version conflict": (409, "conflict"),
    "forbidden": (403, "forbidden"),
    "an invalid body": (422, "invalid-body"),
}


class World:
    """One service, its tenant, the names of what the scenario made and the last answer."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.serve(ToyService())

    def serve(self, service: ToyService) -> None:
        """Serve ``service`` with an empty library (the previous service, if any, is closed)."""
        if hasattr(self, "http"):
            self.close_service()
        self.service = service
        self.lifespan = service.app.router.lifespan_context(service.app)
        self.http = service.client()
        self.run(self.lifespan.__aenter__())
        self.shelves = Shelves(self.run(Scene.set_up(service, self.http)))
        self.iris: dict[str, str] = {}  # the name of a shelf, a book or an author -> its IRI
        self.read: dict[str, str] = {}  # the same names -> the version they were read at
        self.nesting: set[str] = set()  # the shelves that may hold shelves
        self.answer: httpx.Response | None = None
        self.books_before = 0

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close_service(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))

    def close(self) -> None:
        self.close_service()
        self.loop.close()

    def shelf(self, name: str, *members: str, member_class: str = "Book") -> None:
        iri = self.run(
            self.shelves.shelf(*(self.iris[m] for m in members), member_class=member_class)
        )
        self.iris[name] = iri
        self.read[name] = self.run(self.shelves.version(iri))

    def books(self) -> int:
        listing = self.run(
            self.http.get(
                f"{self.shelves.scene.tenant}/books", headers=self.shelves.scene.headers("ada")
            )
        )
        return int(listing.json()["total"])

    def holds(self, shelf: str) -> list[str]:
        got = self.run(
            self.http.get(
                self.shelves.url(self.iris[shelf]), headers=self.shelves.scene.headers("ada")
            )
        )
        return sorted(got.json().get("has_part") or [])

    def put_shelf(self, name: str, *members: str) -> WriteOperation:
        """``name`` now holds ``members``, written at the version it was read at."""
        held = [self.iris[m] for m in members]
        return op(
            PUT,
            "shelves",
            self.iris[name],
            self.read[name],
            body_of(nesting_shelf(has_part=held))
            if name in self.nesting
            else {**SHELF_BODY, "has_part": held},
        )

    def send(self, who: str, *operations: WriteOperation) -> None:
        scene = self.shelves.scene
        self.books_before = self.books()
        self.answer = self.run(
            self.http.post(
                f"{scene.tenant}/rp-transactions",
                content=WriteBatch(operations=list(operations)).model_dump_json(exclude_none=True),
                headers=scene.headers(who.lower(), **{"Content-Type": "application/json"}),
            )
        )


def op(
    method: WriteMethod,
    rp_path: str,
    iri: str | None = None,
    if_match: str | None = None,
    body: dict | None = None,
) -> WriteOperation:
    return WriteOperation(
        method=method,
        rp_path=rp_path,
        id=iri.rsplit("/", 1)[1] if iri else None,
        if_match=if_match,
        body=body,
    )


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


@given(
    parsers.parse(
        'Ada has a library with the shelf "{shelf}" holding the book "{book}" and the empty shelf "{empty}"'
    )
)
def _library(world: World, shelf: str, book: str, empty: str) -> None:
    world.iris[book] = world.run(world.shelves.book())
    world.shelf(shelf, book)
    world.shelf(empty)


@given(parsers.parse('the shelf "{shelf}" changed since Ada read it'))
def _changed_since(world: World, shelf: str) -> None:
    body = {**SHELF_BODY, "label": "Renamed", "has_part": world.holds(shelf)}
    changed = world.run(
        world.http.put(
            world.shelves.url(world.iris[shelf]),
            json=body,
            headers=world.shelves.scene.headers("ada", **{"If-Match": world.read[shelf]}),
        )
    )
    assert changed.status_code == 200, changed.text  # the version Ada read is now old


@given(parsers.parse('Bob may change the shelf "{allowed}" but not "{other}"'))
def _bob_may_change(world: World, allowed: str, other: str) -> None:
    scene = world.shelves.scene

    def edit(held: GrantSet) -> GrantSet:
        reader = Grant(assignee=principal_of("bob"), target=scene.tenant_iri, role="reader")
        modify = Grant(
            assignee=principal_of("bob"),
            target=str(graph_iri(world.iris[allowed])),
            action=Action.MODIFY,
        )
        return GrantSet(grants=[*held.grants, reader, modify])

    world.run(reshape_grants(scene, edit))


@given(parsers.parse('the nesting shelves "{x}" and "{y}", neither holding the other'))
def _nesting(world: World, x: str, y: str) -> None:
    for name in (x, y):
        iri = world.run(world.shelves.made("shelves", body_of(nesting_shelf())))
        world.iris[name] = iri
        world.nesting.add(name)
        world.read[name] = world.run(world.shelves.version(iri))


@given(
    parsers.parse('the shelf "{shelf}" holds the author "{author}", which nothing else refers to')
)
def _holds_author(world: World, shelf: str, author: str) -> None:
    world.iris[author] = world.run(world.shelves.made("authors", AUTHOR_BODY))
    world.shelf(shelf, author, member_class="Author")


@given(parsers.parse("a transaction takes at most {limit:d} changes"))
def _limit(world: World, limit: int) -> None:
    toolkit = ToolkitSettings(limits=LimitSettings(max_roots=limit))
    world.serve(ToyService(toolkit=toolkit))


@when(
    parsers.re(
        r'(?P<who>Ada|Bob) sends together: shelf "(?P<first>[^"]+)" now holds "(?P<member>[^"]+)", '
        r'then shelf "(?P<second>[^"]+)" now holds (?:nothing|"(?P<held>[^"]+)")'
    )
)
def _sends_two_shelves(
    world: World, who: str, first: str, member: str, second: str, held: str | None
) -> None:
    world.send(
        who,
        world.put_shelf(first, member),
        world.put_shelf(second, *([held] if held else [])),
    )


@when(
    parsers.parse(
        'Ada sends together: shelf "{shelf}" now holds nothing, then delete the author "{author}"'
    )
)
def _sends_unlink_and_delete(world: World, shelf: str, author: str) -> None:
    version = world.run(world.shelves.version(world.iris[author], "authors"))
    world.send("Ada", world.put_shelf(shelf), op(DELETE, "authors", world.iris[author], version))


@when(parsers.re(r"Ada sends together three new books(?P<untitled>, the third without a title)?$"))
def _sends_books(world: World, untitled: str | None) -> None:
    bad = {k: v for k, v in DUNE_BODY.items() if k != "label"}
    bodies = [DUNE_BODY, DUNE_BODY, bad if untitled else DUNE_BODY]
    world.send("Ada", *(op(POST, "books", body=body) for body in bodies))


@when(parsers.parse('Ada sends together two changes of the shelf "{shelf}"'))
def _sends_twice(world: World, shelf: str) -> None:
    again = world.put_shelf(shelf)
    world.send("Ada", again, again)


@when(parsers.parse('Ada changes the shelf "{shelf}" to hold nothing'))
def _changes_shelf(world: World, shelf: str) -> None:
    world.send("Ada", world.put_shelf(shelf))
    assert world.answer is not None, "the shelf was sent"
    assert world.answer.status_code == 200, "the shelf was changed"


@when(parsers.parse('Ada deletes the author "{author}"'))
def _deletes_author(world: World, author: str) -> None:
    version = world.run(world.shelves.version(world.iris[author], "authors"))
    world.send("Ada", op(DELETE, "authors", world.iris[author], version))
    assert world.answer is not None, "the author was sent"
    assert world.answer.status_code == 200, "the author was deleted"


@then("both changes are stored, each with its new version")
def _both_stored(world: World) -> None:
    assert world.answer is not None, "the changes were sent"
    assert world.answer.status_code == 200, world.answer.text
    results = WriteBatchResult.model_validate(world.answer.json()).results
    assert [r.status for r in results] == [200, 200], "one result per change, in order"
    stored = [world.run(world.shelves.version(r.iri)) for r in results]
    assert [f'"{r.version}"' for r in results] == stored, "each result carries the version stored"


@then(parsers.parse('the shelf "{shelf}" holds the {kind} "{name}"'))
def _shelf_holds(world: World, shelf: str, kind: str, name: str) -> None:
    assert world.holds(shelf) == [world.iris[name]], f"the shelf {shelf} holds the {kind} {name}"


@then(parsers.parse('the shelf "{shelf}" holds nothing'))
def _shelf_empty(world: World, shelf: str) -> None:
    assert world.holds(shelf) == [], f"the shelf {shelf} holds nothing"


@then("neither shelf holds the other")
def _neither(world: World) -> None:
    assert (world.holds("x"), world.holds("y")) == ([], []), "neither shelf holds the other"


@then(
    parsers.re(
        r"the answer is (?P<kind>a version conflict|forbidden|an invalid body) for change (?P<n>\d+)$"
    )
)
def _refused(world: World, kind: str, n: str) -> None:
    assert world.answer is not None, "the changes were sent"
    status, slug = ANSWERS[kind]
    assert_problem(world.answer, status, slug)
    assert world.answer.headers.get(INDEX) == n, (
        f"the Operation-Index header: {world.answer.headers}"
    )


@then(parsers.parse('the answer is in use, naming the shelf "{shelf}"'))
def _in_use(world: World, shelf: str) -> None:
    assert world.answer is not None, "the changes were sent"
    problem = assert_problem(world.answer, 409, "in-use", model=InUseProblem)
    assert isinstance(problem, InUseProblem), "the body is an in-use problem"
    assert [r.referrer for r in problem.referrers or []] == [world.iris[shelf]], (
        "the shelf holding the author is named"
    )


@then("the answer is too large, for no change in particular")
def _too_large(world: World) -> None:
    assert world.answer is not None, "the changes were sent"
    assert_problem(world.answer, 413, "payload-too-large")
    assert INDEX not in world.answer.headers, "no change is named"


@then("no new book is stored")
def _no_new_book(world: World) -> None:
    assert world.books() == world.books_before, "no book was created"


@then(parsers.parse('the author "{author}" is gone'))
def _author_gone(world: World, author: str) -> None:
    assert world.run(world.shelves.stored(world.iris[author])) == {}, "the author is gone"
