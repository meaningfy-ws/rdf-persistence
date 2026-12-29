"""The rows of ``graphql_parity.feature`` that read across classes (graphql-rest-coverage D-14, D-16, INV-2).

``rpLookup`` and ``rpSearch`` beside REST's ``rp-lookup`` and ``rp-search``. The rows only read, so
they share two tenants of their own, made once per service. The order compared is one the service
fixes: by rank, then by label, then by IRI, and the IRIs rise as they are minted in either tenant.
``tests.parity_world`` names this module in ``STEP_MODULES`` and has the step that compares refusals.
"""

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any
from urllib.parse import urlencode

import pytest
from pytest_bdd import parsers, then, when

from tests import parity_data
from tests.parity_data import CALLERS, Library
from tests.parity_runner import Outcome, Parity, bare
from tests.scene import Scene

CAPABILITY = "rp-graphql-surface"
ACROSS = "GraphQL looks up and searches across classes"
_SAME_HITS = pytest.mark.spec(CAPABILITY, ACROSS, "the same hits as the HTTP API")
_REFUSED = pytest.mark.spec(CAPABILITY, ACROSS, "a text the HTTP API refuses")
SPEC_SCENARIOS = {
    "the same lookup": _SAME_HITS,
    "the same search": _SAME_HITS,
    "the same refused lookup": _REFUSED,
    "the same refused search": _REFUSED,
}

# slots both fields read, closed to the assistant here beside those of every row
_CLOSED = (("Book", "description"), ("Pamphlet", "description"))
_ODD = 'Odd "x\\y" } # > .* $text'

# each way to ask, with the GraphQL field, the last part of REST's path and the keys of the page
FIELDS = {
    "looks up": ("rpLookup", "rp-lookup", ""),
    "searches for": ("rpSearch", "rp-search", "next_offset"),
}
TEXTS: dict[str, dict[str, Any]] = {
    "a word": {"text": "dune"},
    "a word among the books": {"text": "dune", "types": ["books"]},
    "a word, two hits a page": {"text": "dune", "limit": 2},
    "signs of a query": {"text": _ODD[4:]},
    "a string that is closed": {"text": '") || true || ("'},
    "the IRI of a book": {"text": "<dune>"},
    "a text too long": {"text": "a" * 201},
    "a word in a class by its name": {"text": "dune", "types": ["Book"]},
    "a word, too many hits a page": {"text": "dune", "limit": 201},
}

_READER = "a reader"
_ASSISTANT = "a reader without the right to a slot"
_EDITOR = "an editor with a Prohibition on a book"
# What REST finds, the premise of each row: "guide" and "emma" hold the word in a description only.
FOUND = {
    ("looks up", _READER, "a word"): "dune map twin messiah guide",
    ("looks up", _ASSISTANT, "a word"): "dune map twin messiah",
    ("looks up", _EDITOR, "a word"): "map twin messiah guide",
    ("looks up", _READER, "a word among the books"): "dune messiah",
    ("looks up", _READER, "signs of a query"): "odd",
    ("looks up", _READER, "a string that is closed"): "",
    ("looks up", _READER, "the IRI of a book"): "dune",
    ("looks up", _EDITOR, "the IRI of a book"): "",
    ("searches for", _READER, "a word"): "dune map twin messiah emma guide",
    ("searches for", _ASSISTANT, "a word"): "dune map twin messiah",
    ("searches for", _EDITOR, "a word"): "map twin messiah emma guide",
    ("searches for", _READER, "a word among the books"): "dune messiah emma",
    ("searches for", _READER, "signs of a query"): "odd",
    ("searches for", _READER, "a string that is closed"): "",
    ("searches for", _READER, "a word, two hits a page"): "dune map | twin messiah | emma guide",
    ("searches for", _ASSISTANT, "a word, two hits a page"): "dune map | twin messiah",
    ("searches for", _EDITOR, "a word, two hits a page"): "map twin | messiah emma | guide",
}


# --- the tenants ------------------------------------------------------------------------------------


async def _library(parity: Parity) -> Library:
    """The library of every row, with three pamphlets and a book whose title holds signs of a query."""
    scene = await Scene.set_up(parity.service, parity.http)
    library = Library(scene, {"dune": scene.book_iri})
    await library.fill()
    await library.make("guide", "pamphlets", label="Guide", description="A dune guide.")
    for name in ("map", "twin"):  # one label, so their IRIs order them
        await library.make(name, "pamphlets", label="Dune map", description="Folded.")
    await library.make("odd", "books", label=_ODD, description="Quoted.")
    await library.grant()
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


@dataclass
class Asked:
    """What each surface answered, and the names REST is expected to find, a page after the other."""

    rest: Outcome
    graphql: Outcome
    found: list[list[str]] = field(default_factory=list)


def _hit(world: Parity, item: dict[str, Any]) -> dict[str, Any]:
    """``item`` as it reads in either tenant: its ``iri`` and its ``id`` are the aggregate's name, on both surfaces."""
    return {**bare(world.named(item)), "id": world.names[item["id"]]}


async def _page_by_rest(
    world: Parity, how: str, asked: dict[str, Any], who: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    sent = {"type" if name == "types" else name: value for name, value in asked.items()}
    sent["text"] = world.filled(world.first, sent["text"])
    query = urlencode(sent, doseq=True)
    answer = await world.get(world.first, who, FIELDS[how][1], query)
    return (answer.json(), None) if answer.is_success else (None, answer.json())


async def _page_by_graphql(
    world: Parity, how: str, asked: dict[str, Any], who: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    name, _, keys = FIELDS[how]
    given = ", ".join(f"{key}: {json.dumps(value)}" for key, value in asked.items())
    query = f"{{ {name}({given}) {{ {keys} items {{ iri type rp_path id label }} }} }}"
    answer = await world.post(world.second, who, query)
    page = answer["data"][name]
    if page is None:
        (error,) = answer["errors"]
        assert error["path"] == [name], error
        return None, error["extensions"]["problem"]
    assert "errors" not in answer, answer
    return page, None


async def _walked(world: Parity, page_by: Any, how: str, text: str, who: str) -> Outcome:
    """Every page of the answer, each asked by the ``next_offset`` this surface gave with the one before."""
    asked, found = dict(TEXTS[text]), Outcome()
    while True:
        page, problem = await page_by(world, how, asked, who)
        if problem is not None:
            said = {key: value for key, value in problem.items() if key != "instance"}
            return Outcome(problem=world.named(said))
        found.items += [_hit(world, item) for item in page["items"]]
        offset = page.get("next_offset")
        found.pages.append({"next_offset": offset, "size": len(page["items"])})
        if offset is None:
            return found
        assert offset > asked.get("offset", 0), f"the pages go on: {page}"
        asked["offset"] = offset


# --- the steps -------------------------------------------------------------------------------------


@when(
    parsers.re(
        rf"(?P<caller>{'|'.join(CALLERS)}) (?P<how>{'|'.join(FIELDS)})"
        rf" (?P<text>{'|'.join(TEXTS)}) over both surfaces$"
    ),
    target_fixture="asked",
)
def _asks(
    parity: Parity, caller: str, how: str, text: str, monkeypatch: pytest.MonkeyPatch
) -> Asked:
    world, kit = _two_tenants(parity), parity.service.kit
    monkeypatch.setattr(parity_data, "PROTECTED", (*parity_data.PROTECTED, *_CLOSED))
    closed = parity_data.policy().with_iris(kit.iris).with_slot_rules(kit.view)
    monkeypatch.setattr(kit, "policy", closed)
    rest, graphql = (
        world.run(_walked(world, page_by, how, text, CALLERS[caller]))
        for page_by in (_page_by_rest, _page_by_graphql)
    )
    pages = FOUND.get((how, caller, text), "").split("|")
    return Asked(rest, graphql, [page.split() for page in pages])


@then("both answer the same hits, in the same order, page by page")
def _same_hits(asked: Asked) -> None:
    rest, graphql = asked.rest, asked.graphql
    assert rest.problem is None, f"REST answers: {rest.problem}"
    assert graphql.problem is None, f"GraphQL refuses what REST answers: {graphql.problem}"
    names = [name for page in asked.found for name in page]
    assert [item["id"] for item in rest.items] == names, "the premise: what REST finds"
    sizes = [len(page) for page in asked.found]
    assert [page["size"] for page in rest.pages] == sizes, "the premise: REST's pages"
    assert graphql.items == rest.items, "each key of each hit, in order"
    assert graphql.pages == rest.pages, "the size and the next offset of each page"
