"""The steps of ``graphql_parity.feature`` (graphql-read-write D-18, INV-1, INV-7).

Two tenants of one toy service hold the same data. An act goes over the HTTP API in the first and over
GraphQL in the second, and the two outcomes are compared with each IRI, time and cursor mapped.
``tests.parity_data`` holds the callers and the data, ``tests.parity_acts`` the acts and
``tests.parity_runner`` what runs them.

Not a test file: ``tests/feature/test_graphql_parity.py`` runs the steps in memory and
``tests/integration/api/test_graphql_parity_fuseki.py`` on the container; each registers what
``steps()`` gives and a fixture ``parity``.
"""

import json
import sys
from dataclasses import dataclass
from typing import Any

import pytest
from pytest_bdd import given, parsers, then, when
from rdflib.compare import isomorphic

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.persistence.services.list_request import sort_keys
from tests import (
    parity_aggregates,
    parity_around,
    parity_collaboration,
    parity_context,
    parity_search,
)
from tests.parity_acts import INJECTED, LEAKS, READS, REFUSED, SELECTED, Act, books
from tests.parity_data import CALLERS, Library
from tests.parity_follow import FOLLOWERS, Followed, followed, refused_follow
from tests.parity_runner import Outcome, Parity, bare, same_but_closed
from tests.parity_write_cases import REFUSED_WRITES, WRITTEN, Write
from tests.parity_writes import Left, left_by, lines
from tests.scene import Scene
from tests.toy_service import ADA, RITA

# the modules whose steps a runner takes: a stage that adds one names it here
STEP_MODULES = [
    sys.modules[__name__],
    parity_aggregates,
    parity_around,
    parity_collaboration,
    parity_context,
    parity_search,
]


def steps() -> dict[str, Any]:
    """What a runner registers as its own: the steps of each of ``STEP_MODULES``, and ``acts``."""
    found = {
        name: obj
        for module in STEP_MODULES
        for name, obj in vars(module).items()
        if name.startswith("pytestbdd_")
    }
    return found | {"acts": acts}


# --- the specification's scenario of each scenario here ---------------------------------------------

CAPABILITY = "rp-graphql-surface"
SERVES = "A GraphQL endpoint serves the schema's aggregates"
CHECKED = "GraphQL reads pass the same access check as the HTTP API"
BOUNDS = "GraphQL bounds what a request costs"
PARENTS = "A parent class is served with each item's own fields"
WRITES = "GraphQL writes aggregates as the HTTP API does"
REFUSALS = "A refused mutation carries the HTTP API's problem"
FOLLOWS = "A client follows a tenant's changes over GraphQL"
_ONE_BOOK = pytest.mark.spec(CAPABILITY, WRITES, "a caller with a right on one book only")
SPEC_SCENARIOS = {
    "the same changes followed": [
        pytest.mark.spec(CAPABILITY, FOLLOWS, "the same changes as the event stream"),
        pytest.mark.spec(CAPABILITY, FOLLOWS, "a change arrives with its aggregate"),
    ],
    "the same writes": [
        pytest.mark.spec(CAPABILITY, WRITES, "a write is the HTTP API's write"),
        _ONE_BOOK,
    ],
    "the same refused writes": [
        pytest.mark.spec(CAPABILITY, REFUSALS, "a refusal is the HTTP API's refusal"),
        _ONE_BOOK,
    ],
    "the same reads": [
        pytest.mark.spec(CAPABILITY, SERVES, "a page with filters"),
        pytest.mark.spec(CAPABILITY, CHECKED, "the same books as the HTTP API"),
        pytest.mark.spec(CAPABILITY, PARENTS, "a page of mixed classes"),
    ],
    "the same refused reads": [
        pytest.mark.spec(CAPABILITY, SERVES, "a condition the listing refuses"),
        pytest.mark.spec(CAPABILITY, CHECKED, "a prohibited book"),
    ],
    "the same order for each sort": pytest.mark.spec(CAPABILITY, SERVES, "a page with filters"),
    "a value that tries an injection": pytest.mark.spec(
        CAPABILITY, BOUNDS, "a filter value that tries an injection"
    ),
    "a closed slot has no other way in": pytest.mark.spec(
        CAPABILITY, CHECKED, "the same books as the HTTP API"
    ),
    "the same refused follow": _ONE_BOOK,
    **parity_aggregates.SPEC_SCENARIOS,
    **parity_around.SPEC_SCENARIOS,
    **parity_collaboration.SPEC_SCENARIOS,
    **parity_context.SPEC_SCENARIOS,
    **parity_search.SPEC_SCENARIOS,
}


# --- the steps -------------------------------------------------------------------------------------


@dataclass
class Asked:
    """What a scenario asked, and what it was answered."""

    act: Act
    rest: Outcome
    graphql: Outcome


@given("two library tenants with the same shelves, books, authors and magazines")
def _two_tenants(parity: Parity) -> None:
    """The background: ``parity`` holds them."""


@given("GraphQL switched on")
def _switched_on(parity: Parity) -> None:
    assert parity.service.kit.toolkit.graphql.enabled


@when(
    parsers.re(rf"(?P<caller>{'|'.join(CALLERS)}) asks both surfaces for (?P<read>.+)$"),
    target_fixture="asked",
)
def _asks(parity: Parity, caller: str, read: str, acts: dict[str, Act]) -> Asked:
    act = acts[read]
    return Asked(act, *parity.run(parity.both(act, CALLERS[caller])))


@pytest.fixture
def acts(request: pytest.FixtureRequest) -> dict[str, Act]:
    """The acts of the scenario's outline: one phrase may be a read for one caller and a refusal for another."""
    return REFUSED if "refused" in request.node.name else READS


@then("both answer the same aggregates, in the same order, with the same total")
def _same_answer(asked: Asked) -> None:
    rest, graphql = asked.rest, asked.graphql
    assert rest.problem is None, f"REST answers: {rest.problem}"
    assert graphql.problem is None, f"GraphQL refuses what REST answers: {graphql.problem}"
    assert tuple(item["id"] for item in rest.items) == asked.act.found, "the premise"
    assert [item["id"] for item in graphql.items] == [item["id"] for item in rest.items]
    assert graphql.pages == rest.pages, "the total, the paging and the end of each page"
    for shown, expected in zip(graphql.items, rest.items, strict=True):
        # dune is the one aggregate closed to a caller who may read a page that refers to it
        same_but_closed(expected, shown, {"dune"})


@then("both answer the same problem")
def _same_problem(asked: Asked) -> None:
    assert asked.rest.problem is not None, f"REST refuses it: {asked.rest.items}"
    assert asked.graphql.problem is not None, f"REST refuses it, GraphQL not: {asked.graphql.items}"
    said = f"REST: {asked.rest.problem}; GraphQL: {asked.graphql.problem}"
    assert asked.graphql.problem == asked.rest.problem, said


WRITERS = {
    "a librarian": ADA,
    "a reader": RITA,
    "a caller with a right on one book only": "mia",  # may modify ulysses, and nothing else
}


async def _written(parity: Parity, who: str, write: Write) -> tuple[Left, Left]:
    """``write`` in two tenants of its own, so no write changes what another row reads."""
    libraries = []
    for _ in range(2):
        scene = await Scene.set_up(parity.service, parity.http)
        libraries.append(Library(scene, {"dune": scene.book_iri}))
        await libraries[-1].fill()
        await libraries[-1].grant(own=Action.MODIFY)
    world = Parity(parity.service, parity.http, libraries)
    return await left_by(world, who, write, SELECTED[write.collection][1])


@when(
    parsers.re(rf"(?P<caller>{'|'.join(WRITERS)}) does (?P<write>.+) on both surfaces$"),
    target_fixture="written",
)
def _does(parity: Parity, caller: str, write: str) -> tuple[Write, Left, Left]:
    act = WRITTEN[write]
    return act, *parity.run(_written(parity, WRITERS[caller], act))


@when(
    parsers.re(rf"(?P<caller>{'|'.join(WRITERS)}) tries (?P<write>.+) on both surfaces$"),
    target_fixture="written",
)
def _tries(parity: Parity, caller: str, write: str) -> tuple[Write, Left, Left]:
    act = REFUSED_WRITES[write]
    return act, *parity.run(_written(parity, WRITERS[caller], act))


@then("both tenants change alike, with one activity of one kind, and both answer alike")
def _same_write(written: tuple[Write, Left, Left]) -> None:
    _, rest, graphql = written
    assert rest.problem is None, f"REST refuses: {rest.problem}"
    assert graphql.problem is None, f"GraphQL refuses what REST does: {graphql.problem}"
    assert rest.added, "the premise: the write is stored"
    assert len(rest.activities) == 1, f"REST publishes one activity: {rest.activities}"
    assert graphql.activities == rest.activities, "the number and kind of activities"
    for what in ("added", "removed"):
        said, expected = getattr(graphql, what), getattr(rest, what)
        assert isomorphic(said, expected), (
            f"{what}: only GraphQL {lines(said) - lines(expected)};"
            f" only REST {lines(expected) - lines(said)}"
        )
    shown = [None if left.answer is None else bare(left.answer) for left in (graphql, rest)]
    assert shown[0] == shown[1], "the answer"


@then("both refuse it with the same problem, and neither tenant changes")
def _same_refused_write(written: tuple[Write, Left, Left]) -> None:
    write, rest, graphql = written
    assert rest.problem is not None, f"REST accepts it: {rest.answer}"
    assert rest.problem["type"].endswith(f"/{write.problem}"), f"the premise: {rest.problem}"
    assert graphql.problem == rest.problem, f"REST: {rest.problem}; GraphQL: {graphql.problem}"
    for left in (rest, graphql):
        assert (len(left.added), len(left.removed), left.activities) == (0, 0, []), "no change"


@when("a reader asks for the books in each order the listing takes", target_fixture="orders")
def _orders(parity: Parity) -> dict[str, tuple[Outcome, Outcome]]:
    """Both surfaces on one tenant: books that tie are told apart by what differs between two tenants."""
    kit, library = parity.service.kit, parity.second
    outcomes = {}
    for key in sort_keys(kit.view, kit.view.get_class("Book")):
        name = f"{key.removeprefix('-')}_{'desc' if key.startswith('-') else 'asc'}"
        act = books(f"orderBy: {name}", f"sort={key}")
        rest = parity.run(parity.rest(act, RITA, library))
        outcomes[name] = rest, parity.run(parity.graphql(act, RITA, library))
    return outcomes


@then("both answer the books in the same order each time")
def _same_orders(orders: dict[str, tuple[Outcome, Outcome]]) -> None:
    assert len({tuple(i["id"] for i in rest.items) for rest, _ in orders.values()}) > 2, "they vary"
    wrong = {name: pair for name, pair in orders.items() if pair[0] != pair[1]}
    assert not wrong, wrong
    assert all(len(rest.items) == 4 for rest, _ in orders.values()), "each holds every book"


@when(
    parsers.parse(
        "a reader asks both surfaces for books by {place} that closes a string and adds an update"
    ),
    target_fixture="injected",
)
def _injects(parity: Parity, place: str) -> tuple[Outcome, Outcome, bool]:
    before = parity.run(parity.titles())
    rest, graphql = parity.run(parity.both(INJECTED[place], RITA))
    return rest, graphql, parity.run(parity.titles()) == before


@then("both answer alike, no book among them, and no book has changed")
def _alike(injected: tuple[Outcome, Outcome, bool]) -> None:
    rest, graphql, unchanged = injected
    assert graphql == rest
    assert rest.items == [], "nothing matches"
    assert unchanged, "both tenants hold what they held"


@when(
    parsers.parse("a reader without the right to a slot asks GraphQL for its value through {way}"),
    target_fixture="leak",
)
def _leaks(parity: Parity, way: str) -> tuple[str, str, str]:
    value, query = LEAKS[way]
    hidden, shown = (
        json.dumps(parity.run(parity.post(parity.second, who, query))) for who in ("wil", RITA)
    )
    return value, hidden, shown


@then("the answer has no value there, and a reader with the right gets it")
def _no_leak(leak: tuple[str, str, str]) -> None:
    value, hidden, shown = leak
    assert value in shown, f"the premise: a reader is answered the value: {shown}"
    assert value not in hidden, f"a caller without the right is answered the value: {hidden}"
    assert "errors" not in json.loads(hidden), hidden
    both = f"without the right: {hidden}; with it: {shown}"
    expected = json.loads(shown.replace(json.dumps(value), "null"))
    assert _unordered(json.loads(hidden)) == _unordered(expected), both


def _unordered(value: Any) -> Any:
    """``value`` with each list sorted, since the store gives none an order; unlike ``bare``, nulls stay."""
    if isinstance(value, list):
        return sorted(map(_unordered, value), key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, dict):
        return {key: _unordered(item) for key, item in value.items()}
    return value


@when(
    parsers.re(
        rf"(?P<caller>{'|'.join(FOLLOWERS)}) follows both surfaces while a librarian writes books$"
    ),
    target_fixture="follow",
)
def _follows(parity: Parity, caller: str) -> Followed:
    return parity.run(followed(parity.service, parity.http, FOLLOWERS[caller]))


@when(
    "a caller with a right on one book only tries to follow both surfaces",
    target_fixture="follow_refusals",
)
def _follows_without_right(parity: Parity) -> list[tuple[int, dict[str, Any]]]:
    return parity.run(refused_follow(parity, CALLERS["a caller with a right on one book only"]))


@then("both refuse to open the stream with the same problem")
def _same_refused_follow(follow_refusals: list[tuple[int, dict[str, Any]]]) -> None:
    events, subscription = follow_refusals
    assert events[0] == 404, f"the premise: rp-events hides the tenant: {events}"
    assert subscription == events


@then("both tell the same activities, in the same order, with the same changes")
def _same_activities(follow: Followed) -> None:
    told = [(message.kind, message.changed) for message in follow.events]
    assert told == follow.expected, "the premise, on rp-events"
    assert follow.subscription == follow.events


@then("the subscription gives the title of each book it names that is still there")
def _titles(follow: Followed) -> None:
    assert follow.titles == follow.expected_titles


@then(parsers.re(r"the closed book is (?P<named>named|not named) by either surface"))
def _closed_book(follow: Followed, named: str) -> None:
    assert (follow.closed_iri in follow.said) == (named == "named")
