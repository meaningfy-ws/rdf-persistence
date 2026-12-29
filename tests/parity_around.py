"""The rows of ``graphql_parity.feature`` that read what hangs on an aggregate (graphql-rest-coverage D-16, INV-1, INV-7).

The moves, assignments, history, referrers, collections and comments of one book, and the members of
one shelf. The rows only read, so they share two tenants of their own, made once per service.
``tests.parity_world`` names this module in ``STEP_MODULES`` and has the step that compares refusals.
"""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
import pytest
from pytest_bdd import parsers, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from tests.events_follow import reshape_grants
from tests.parity_acts import SELECTED, Act
from tests.parity_data import Library
from tests.parity_runner import Outcome, Parity, bare, parity_of
from tests.scene import Scene, grant_role
from tests.toy import graph_of
from tests.toy_service import ADA, RITA, body_of, nesting_shelf, principal_of, unique_prefix
from tests.unit.api.transition_scene import library_with, move

CAPABILITY = "rp-graphql-surface"
HANGS = "GraphQL reads what hangs on an aggregate"
SPEC_SCENARIOS = {
    "the same lists around one aggregate": [
        pytest.mark.spec(CAPABILITY, HANGS, "the same lists as the HTTP API"),
        pytest.mark.spec(CAPABILITY, HANGS, "the members of a shelf, typed"),
        pytest.mark.spec(CAPABILITY, HANGS, "a comment for another role"),
    ],
    "the same refused lists": pytest.mark.spec(CAPABILITY, HANGS, "a caller without the right"),
    "the same reads by a number": pytest.mark.spec(
        CAPABILITY, "A GraphQL endpoint serves the schema's aggregates", "a page with filters"
    ),
}

CALLERS = {
    "a reader": RITA,
    "a librarian": ADA,
    "an editor with two Prohibitions": "ed",  # on dune, and on the shelf inner
}


# --- the lists, each written once per surface --------------------------------------------------------


@dataclass(frozen=True)
class Listed:
    """One list, as each surface is asked for it: ``path`` ends REST's address, ``item`` and ``page`` are GraphQL's selections."""

    path: str
    item: str
    page: str = "total limit offset"
    of: str = "books/dune"
    query: str = ""
    asked: str = ""

    @property
    def field(self) -> str:
        return f"rp{self.path.capitalize()}"

    @property
    def key(self) -> str:
        """The key of the page's items."""
        return "items" if self.path in ("history", "members") else self.path


_RECORD = (
    "id was_associated_with service_agent started_at_time ended_at_time used_resource"
    " generations { activity at_time entity entity_class entity_version }"
    " invalidations { activity at_time entity entity_class entity_version }"
)
_COUNTED = "total limit offset hidden_count"
LISTS = {
    "the moves made of a book": Listed(
        "transitions", f"{_RECORD} from_state_iri to_state_iri transition_comment"
    ),
    "the assignments made of a book": Listed(
        "assignments", f"{_RECORD} assigned_principals released_principals"
    ),
    "the history of a book": Listed(
        "history",
        "id kind who at started_at service_agent changed { id class_name version at ended_version }",
        page="limit offset next_offset",
    ),
    "what refers to a book": Listed(
        "referrers",
        "referrer referrer_class referrer_slot referrer_rp_path referrer_id referrer_label",
        page=_COUNTED,
        query="with=label",
        asked=", with_label: true",
    ),
    "the collections that hold a book": Listed(
        "collections",
        "collection collection_class collection_rp_path collection_id by_rule",
        page=_COUNTED,
    ),
    "the comments on a book": Listed(
        "comments",
        "id created creator has_target body_value motivated_by comment_audience comment_references"
        " replies_to from_state_iri to_state_iri fields",
        page="total limit offset authors { principal display_name } audience_roles caller_roles"
        " caller names_read",
    ),
    "the members of a shelf": Listed(
        "members",
        f"... on Book {{ {SELECTED['books'][1]} }} ... on Shelf {{ {SELECTED['shelves'][1]} }}",
        page=_COUNTED,
        of="shelves/mixed",
    ),
    "the members of a closed shelf": Listed("members", "id", of="shelves/inner"),
}
# What each list holds for a caller, the premise of its row: the number listed, and hidden.
FOUND = {
    ("a reader", "the moves made of a book"): (2, None),
    ("a reader", "the assignments made of a book"): (1, None),
    ("a reader", "the history of a book"): (4, None),
    ("a reader", "what refers to a book"): (3, 1),
    ("a librarian", "what refers to a book"): (4, 0),
    ("a reader", "the collections that hold a book"): (2, 0),
    ("a reader", "the comments on a book"): (2, None),
    ("a librarian", "the comments on a book"): (4, None),
    ("a reader", "the members of a shelf"): (3, 0),
    ("an editor with two Prohibitions", "the members of a shelf"): (1, 2),
}
# The kind of each activity of dune, oldest first: REST's history does not name it.
KINDS = ("Add", "Assignment", "Transition", "Transition")


# --- the tenants ------------------------------------------------------------------------------------


async def _commented(library: Library, name: str, of: str, **body: Any) -> None:
    await library.make(name, f"books/{library.iris[of].rsplit('/', 1)[1]}/comments", **body)


async def _library(parity: Parity) -> Library:
    """A tenant whose book dune was assigned, moved twice and commented for all and for librarians."""
    scene = await Scene.set_up(parity.service, parity.http)
    library = Library(scene, {"dune": scene.book_iri})
    iris = library.iris
    await library.fill()
    held = [iris[name] for name in ("dune", "ulysses", "inner")]
    await library.make("mixed", "shelves", **body_of(nesting_shelf("Mixed", held)))
    await library.grant()
    await grant_role(scene, "pat", "reader")
    assigned = await scene.http.put(
        f"{scene.book}/assignees",
        json={"assigned_to": [principal_of("pat")]},
        headers=scene.headers(ADA, **{"If-Match": scene.book_etag}),
    )
    assert assigned.status_code == 200, assigned.text
    sent = await move(scene, ADA, {"target_state": "in_review"}, assigned.headers["etag"])
    back = {"target_state": "draft", "comment": "Chapter 3 is missing"}
    returned = await move(scene, ADA, back, sent.headers["etag"])
    assert returned.status_code == 200, returned.text
    moves = await scene.http.get(f"{scene.book}/transitions", headers=scene.headers(ADA))
    iris["reason"] = moves.json()["transitions"][1]["transition_comment"]
    closed = {"comment_audience": ["librarian"]}
    await _commented(library, "open", "dune", body_value="For all")
    await _commented(library, "closed", "dune", body_value="For librarians", **closed)
    await _commented(library, "reply", "dune", body_value="A reply", replies_to=iris["closed"])
    cites = {"comment_references": [iris["dune"]]}
    await _commented(library, "citing", "ulysses", body_value="As in dune", **closed, **cites)

    ban = Prohibition(
        assignee=principal_of("ed"), target=graph_of(iris["inner"]), action=Action.READ
    )
    await reshape_grants(
        scene,
        lambda held: GrantSet(grants=held.grants, prohibitions=[*(held.prohibitions or []), ban]),
    )
    return library


async def _two_libraries(parity: Parity) -> Parity:
    return Parity(parity.service, parity.http, [await _library(parity) for _ in range(2)])


@lru_cache(maxsize=1)
def _two_tenants(parity: Parity) -> Parity:
    """Two new tenants of ``parity``'s service; kept, for no row here writes."""
    world = parity.run(_two_libraries(parity))
    world.run = parity.run
    return world


# --- the answers ------------------------------------------------------------------------------------

_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[^\"]*")
_UUID = re.compile(r"(?:urn:uuid:)?[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def _alike(world: Parity, value: Any) -> Any:
    """``value`` as it reads in either tenant: IRIs by name, no time, and each version by its first place."""
    text = _TIME.sub("a time", json.dumps(world.named(value), sort_keys=True))
    seen: dict[str, str] = {}

    def numbered(found: re.Match[str]) -> str:
        uuid = found[0].removeprefix("urn:uuid:")
        return world.names.get(uuid) or seen.setdefault(uuid, f"version or record {len(seen)}")

    return json.loads(_UUID.sub(numbered, text))


def _activity(item: dict[str, Any], kind: str) -> dict[str, Any]:
    """REST's history ``item``, a ``kind`` that changed one book, in the words of ``RpActivity``."""
    (made,) = item["generations"]
    (ended,) = item.get("invalidations") or [{}]
    change = {
        "id": made["entity"],
        "class_name": "Book",
        "version": made["entity_version"],
        "at": made["at_time"],
        "ended_version": ended.get("entity_version"),
    }
    return {
        "id": item["id"],
        "kind": kind,
        "who": item["was_associated_with"],
        "at": item["ended_at_time"],
        "started_at": item["started_at_time"],
        "changed": [change],
    }


def _page(world: Parity, listed: Listed, page: dict[str, Any]) -> Outcome:
    """The page, its items in the order they came."""
    said = _alike(world, {key: value for key, value in page.items() if value is not None})
    return Outcome(items=[bare(item) for item in said.pop(listed.key)], pages=[said])


def _refused(world: Parity, problem: dict[str, Any]) -> Outcome:
    return Outcome(problem=world.named({k: v for k, v in problem.items() if k != "instance"}))


async def _by_rest(world: Parity, listed: Listed, who: str) -> Outcome:
    collection, name = listed.of.split("/")
    iri = world.first.iris[name].rsplit("/", 1)[1]
    answer: httpx.Response = await world.get(
        world.first, who, f"{collection}/{iri}/{listed.path}", listed.query
    )
    page = answer.json()
    if answer.status_code != 200:
        return _refused(world, page)
    if listed.path == "history":
        page["items"] = [_activity(i, k) for i, k in zip(page["items"], KINDS, strict=True)]
    return _page(world, listed, page)


async def _by_graphql(world: Parity, listed: Listed, who: str) -> Outcome:
    answer = await world.post(
        world.second,
        who,
        f'{{ {listed.field}(id: "<{listed.of.split("/")[1]}>"{listed.asked})'
        f" {{ {listed.page} {listed.key} {{ {listed.item} }} }} }}",
    )
    page = answer["data"][listed.field]
    if page is None:
        (error,) = answer["errors"]
        assert error["path"] == [listed.field], error
        return _refused(world, error["extensions"]["problem"])
    assert "errors" not in answer, answer
    return _page(world, listed, page)


# --- the steps -------------------------------------------------------------------------------------


@dataclass
class Asked:
    """What a scenario asked, and what each surface answered; ``act`` is what a page of a class is asked by."""

    rest: Outcome
    graphql: Outcome
    found: tuple[int, int | None] | None = None
    act: Act | None = None


@when(
    parsers.re(
        rf"(?P<caller>{'|'.join(CALLERS)}) reads (?P<name>{'|'.join(LISTS)}) over both surfaces$"
    ),
    target_fixture="asked",
)
def _reads(parity: Parity, caller: str, name: str) -> Asked:
    world, listed, who = _two_tenants(parity), LISTS[name], CALLERS[caller]
    rest = world.run(_by_rest(world, listed, who))
    graphql = world.run(_by_graphql(world, listed, who))
    return Asked(rest, graphql, FOUND.get((caller, name)))


@then("both answer the same items, in the same order, with the same counts")
def _same_items(asked: Asked) -> None:
    rest, graphql = asked.rest, asked.graphql
    assert rest.problem is None, f"REST answers: {rest.problem}"
    assert graphql.problem is None, f"GraphQL refuses what REST answers: {graphql.problem}"
    held = (len(rest.items), rest.pages[0].get("hidden_count"))
    assert held == asked.found, f"the premise: what REST lists and hides: {rest}"
    assert graphql.pages == rest.pages, "the counts and the paging"
    assert graphql.items == rest.items


# --- a condition on a slot of numbers ---------------------------------------------------------------

# A pamphlet's description as a double: the library has no such slot at the root of an aggregate, and
# a new one would be missing from its generated components. The books keep theirs.
_TAG = (
    "        annotations:\n          rp_lookup: true\n    annotations:\n      rp_path: pamphlets\n"
)
_MEASURED = (_TAG, "        range: double\n    annotations:\n      rp_path: pamphlets\n")
SIZES = {"seven": 7.0, "half": 0.5, "huge": 1e21}
BY_NUMBER = {
    "a whole number": Act(
        "pamphlets", "where: {description: {in: [7]}}", "description=7", ("seven",)
    ),
    "two numbers, one of them large": Act(
        "pamphlets",
        "where: {description: {in: [0.5, 1e21]}}",
        "description=0.5&description=1e21",
        ("half", "huge"),
    ),
}


async def _with_pamphlets(patched: Parity) -> Parity:
    """The tenants of ``patched`` with the pamphlets of ``SIZES``, stored as the service stores one."""
    kit = patched.service.kit
    for library in (patched.first, patched.second):
        tenant = library.scene.tenant_iri
        for name, size in SIZES.items():
            iri = library.iris[name] = str(kit.iris.mint_aggregate(tenant, "pamphlet", "pamphlets"))
            body = {"id": iri, "label": name, "description": size}
            async with kit.session(tenant, principal_of(ADA)) as session:
                graph = kit.documents.expand(body, kit.view.get_class("Pamphlet"))
                await session.add_graph(iri, graph)
    return Parity(patched.service, patched.http, [patched.first, patched.second])


@when(
    parsers.re(r"a reader asks for the pamphlets by (?P<numbers>.+) over both surfaces$"),
    target_fixture="asked",
)
def _by_numbers(
    parity: Parity,
    numbers: str,
    tmp_path: Path,
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> Asked:
    """On the patched library, in a service of its own on the lane's store."""
    selection = "id type: __typename label description created modified creator contributor"
    monkeypatch.setitem(SELECTED, "pamphlets", ("pamphlet", selection))
    opened, prefix = None, None
    if isinstance(parity.service.store, FusekiStore):  # a client of its own: another event loop
        fuseki, toolkit = (request.getfixturevalue(name) for name in ("fuseki", "toolkit"))
        opened = FusekiStore(fuseki.url, fuseki.user, fuseki.password, http=toolkit.http)
        prefix = unique_prefix()
    act = BY_NUMBER[numbers]
    with parity_of(opened, prefix, library_with(tmp_path, _MEASURED)) as patched:
        world = patched.run(_with_pamphlets(patched))
        return Asked(*patched.run(world.both(act, RITA)), act=act)
