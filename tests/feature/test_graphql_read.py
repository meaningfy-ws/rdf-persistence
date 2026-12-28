"""Steps of ``graphql_read.feature``: a caller reads a tenant over GraphQL (rp-graphql-surface).

The toy library is ``tests.sparql_world``, which serves GraphQL beside gated SPARQL: three books
``b1``, ``b2``, ``b3``; Ada is the editor.
"""

import asyncio
import importlib
import shutil
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
from graphql import get_introspection_query
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    SparqlSettings,
    ToolkitSettings,
)
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence_generation.cli import main
from tests.scene import NIL, Scene, ban_reading, problem_of
from tests.sparql_world import World
from tests.toy import TOY_SCHEMA
from tests.toy_service import ADA, DUNE_BODY, OMAR, ToyService

CAPABILITY = "rp-graphql-surface"
SERVES = "A GraphQL endpoint serves the schema's aggregates"
CHECKED = "GraphQL reads pass the same access check as the HTTP API"
BOUNDS = "GraphQL bounds what a request costs"
SPEC_SCENARIOS = {
    name: pytest.mark.spec(CAPABILITY, requirement, name)
    for requirement, names in (
        (
            SERVES,
            (
                "a nested read in one query",
                "a page with filters",
                "a mutation is refused",
                "adding a class adds its type",
            ),
        ),
        (
            CHECKED,
            (
                "a prohibited book",
                "a hidden reference",
                "a hidden tenant",
                "the same books as the HTTP API",
            ),
        ),
        (BOUNDS, ("a limit", "a filter value that tries an injection")),
    )
    for name in names
}

scenarios("graphql_read.feature")

BOOK_QUERY = (
    "query($i: ID!) { book(id: $i) { id label chapters { number } written_by { id label } } }"
)
SERIES = """  Series:
    title: Series
    description: A series of books; an aggregate root.
    class_uri: lib:Series
    mixins: [AggregateRoot, Described, Tracked]
    annotations:
      rp_path: series
      database: tenant
"""
PROJECT = """[[tool.rp-generate]]
schema = "library.yaml"
package = "series_library.domain.generated"
python = "domain/generated"
migrations = "migrations"
"""
SETTINGS = {
    "a depth of 4": {"max_depth": 4},
    "at most 10 root fields": {"max_root_fields": 10},
    "at most 50 contains texts": {},  # the default of the listings' own setting
    "at most 2 aggregates": {"max_aggregates": 2},
    "the listing's largest page": {},
}
QUERIES = {
    "a query nested 5 deep": '{ book(id: "x") { sequel_of { sequel_of { sequel_of { id } } } } }',
    "the standard introspection query": get_introspection_query(),
    "11 aliased pages of books": "{ "
    + " ".join(f"p{n}: bookPage {{ total }}" for n in range(11))
    + " }",
    "2 pages with 26 texts each": (
        "query($t: [String!] = [" + '"r" ' * 26 + "])"
        " { a: bookPage(where: {label: {contains: $t}}) { total }"
        " b: bookPage(where: {label: {contains: $t}}) { total } }"
    ),
    "a page of 2 books with each author": (
        '{ bookPage(where: {label: {contains: ["rdf"]}}, limit: 2)'
        " { items { id written_by { id } } } }"
    ),
    "a page larger than it": f"{{ bookPage(limit: {PAGE + 1}) {{ total }} }}",
}


@dataclass
class Seen:
    """What a scenario made and was answered."""

    book: str = ""
    author: str = ""
    answer: dict[str, Any] = field(default_factory=dict)
    responses: list[httpx.Response] = field(default_factory=list)
    queries: int = 0
    updates: int = 0
    service: ToyService | None = None


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()
    made.loop.close()


@pytest.fixture
def seen() -> Seen:
    return Seen()


def post(world: World, query: str, variables: Any = None, who: str = ADA) -> httpx.Response:
    scene = world.scene
    return world.run(
        world.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": query, "variables": variables},
            headers=scene.headers(who),
        )
    )


def ask(world: World, seen: Seen, query: str, variables: Any = None) -> None:
    """Ada's query, and how many queries and updates the store had been sent before it."""
    seen.queries, seen.updates = len(world.store.sent("query")), len(world.store.sent("update"))
    answered = post(world, query, variables)
    assert answered.status_code == 200, answered.text
    seen.answer = answered.json()


def rest(world: World, path: str, **params: str) -> httpx.Response:
    return world.run(
        world.http.get(
            f"{world.scene.tenant}/{path}", params=params, headers=world.scene.headers(ADA)
        )
    )


def made(world: World, path: str, body: dict[str, Any]) -> str:
    scene = world.scene
    response = world.run(
        world.http.post(f"{scene.tenant}/{path}", json=body, headers=scene.headers(ADA))
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def authored(world: World, label: str) -> tuple[str, str]:
    author = made(world, "authors", {"label": f"{label} author", "description": "Writes."})
    return made(world, "books", {**DUNE_BODY, "label": label, "written_by": author}), author


def failures(seen: Seen) -> list[tuple[list[str | int], int]]:
    """Each error of a resolver: its path and its problem's status."""
    return [
        (error["path"], error["extensions"]["problem"]["status"]) for error in seen.answer["errors"]
    ]


# --- given ---------------------------------------------------------------------------------------


@given("a library tenant with three books and GraphQL switched on")
def _library(world: World) -> None:
    """The background: the world is served so."""


@given("a book with chapters and an author")
def _authored(world: World, seen: Seen) -> None:
    seen.book, seen.author = authored(world, "Dune again")


@given(parsers.parse('a fourth book "{label}"'))
def _fourth(world: World, label: str) -> None:
    made(world, "books", {**DUNE_BODY, "label": label})


@given(parsers.parse('Ada is barred from reading the book "{name}"'))
def _barred(world: World, name: str) -> None:
    world.run(ban_reading(world.scene, world.books[name]))


@given("Ada is barred from reading that author")
def _barred_author(world: World, seen: Seen) -> None:
    world.run(ban_reading(world.scene, seen.author))


@given(parsers.parse('a schema with one more served class, "Series"'), target_fixture="model")
def _one_more(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, ModuleType]:
    """The toy library's schema with ``Series``, generated afresh: its file and its generated package."""
    project = tmp_path / "series_library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert "  Author:\n" in books, "the fixture declares its classes so"
    (project / "books.yaml").write_text(books.replace("  Author:\n", f"{SERIES}  Author:\n"))
    (project / "pyproject.toml").write_text(PROJECT)
    assert main(["--project", str(project / "pyproject.toml")]) == 0, "the fixture must generate"
    monkeypatch.syspath_prepend(str(tmp_path))
    return project / "library.yaml", importlib.import_module("series_library.domain.generated")


@given(parsers.parse("GraphQL bounded to {setting}"))
def _bounded(world: World, setting: str) -> None:
    world.serve(SparqlSettings(), GraphqlSettings(enabled=True, **SETTINGS[setting]))


@given('two books "rdf one" and "rdf two", each with an author')
def _rdf_books(world: World) -> None:
    for label in ("rdf one", "rdf two"):
        authored(world, label)


# --- when ----------------------------------------------------------------------------------------


@when("Ada queries the book with its chapters and its author's name")
def _nested(world: World, seen: Seen) -> None:
    ask(world, seen, BOOK_QUERY, {"i": seen.book})


@when(parsers.parse('Ada pages the books whose title contains "{word}", two at a time'))
def _filtered(world: World, seen: Seen, word: str) -> None:
    ask(
        world,
        seen,
        f'{{ bookPage(where: {{label: {{contains: ["{word}"]}}}}, limit: 2)'
        " { total items { id label } } }",
    )
    seen.responses.append(rest(world, "books", **{"label~": word, "limit": "2"}))


@when("Ada sends a mutation")
def _mutation(world: World, seen: Seen) -> None:
    ask(world, seen, "mutation { createBook { id } }")


@when("the service starts with GraphQL switched on")
def _starts(seen: Seen, model: tuple[Path, ModuleType]) -> None:
    schema, package = model
    toolkit = ToolkitSettings(graphql=GraphqlSettings(enabled=True))
    seen.service = ToyService(schema=schema, package=package, toolkit=toolkit)


@when(parsers.parse('Ada pages all books and reads the book "{name}" by its IRI'))
def _page_and_read(world: World, seen: Seen, name: str) -> None:
    seen.book = world.books[name]
    ask(
        world,
        seen,
        "query($i: ID!) { bookPage { total items { id } } book(id: $i) { id } }",
        {"i": seen.book},
    )
    seen.responses.append(rest(world, f"books/{seen.book.rsplit('/', 1)[-1]}"))


@when("Omar, an outsider, sends a query to the tenant and to an absent tenant")
def _outsider(world: World, seen: Seen) -> None:
    query = "{ bookPage { total } }"
    scene = world.scene
    absent = f"{scene.tenant.rsplit('/', 1)[0]}/{NIL}1/rp-graphql"
    seen.responses.append(post(world, query, who=OMAR))
    seen.responses.append(
        world.run(world.http.post(absent, json={"query": query}, headers=scene.headers(OMAR)))
    )


@when("Ada lists the books over the HTTP API and pages them over GraphQL")
def _list_and_page(world: World, seen: Seen) -> None:
    seen.responses.append(rest(world, "books"))
    ask(world, seen, "{ bookPage { items { id } } }")


@when(parsers.re(r"Ada sends (?P<query>(?!a mutation$).+)$"))
def _sends(world: World, seen: Seen, query: str) -> None:
    ask(world, seen, QUERIES[query])


@when("Ada pages books with a title filter whose value closes the string and adds a pattern")
def _injection(world: World, seen: Seen) -> None:
    value = 'x" } ; INSERT DATA { <urn:a> <urn:b> "c" } #'
    ask(
        world,
        seen,
        "query($v: String!) { bookPage(where: {label: {contains: [$v]}}) { total items { id } } }",
        {"v": value},
    )


# --- then ----------------------------------------------------------------------------------------


@then("the response holds what the HTTP API returns for the book and the author")
def _as_rest(world: World, seen: Seen) -> None:
    book = rest(world, f"books/{seen.book.rsplit('/', 1)[-1]}").json()
    author = rest(world, f"authors/{seen.author.rsplit('/', 1)[-1]}").json()
    assert seen.answer == {
        "data": {
            "book": {
                "id": book["id"],
                "label": book["label"],
                "chapters": [{"number": c["number"]} for c in book["chapters"]],
                "written_by": {"id": author["id"], "label": author["label"]},
            }
        }
    }, "the book, its chapters and the author's name"


@then(
    "the page holds the books, the order and the total of the HTTP API's listing with that filter"
)
def _page_as_rest(seen: Seen) -> None:
    listed = seen.responses[0].json()
    page = seen.answer["data"]["bookPage"]
    assert listed["total"] == 3, "more match than one page holds"
    assert page["total"] == listed["total"], "the same total"
    assert [i["id"] for i in page["items"]] == [i["id"] for i in listed["items"]], "the same order"


@then("the response holds an error and no data")
def _error_no_data(seen: Seen) -> None:
    assert list(seen.answer) == ["errors"], seen.answer


@then("no aggregate changes")
def _no_change(world: World, seen: Seen) -> None:
    assert len(world.store.sent("update")) == seen.updates, "nothing was written"


@then(
    parsers.parse('the endpoint serves the type "Series" and the query fields "{one}" and "{two}"')
)
def _serves_series(seen: Seen, one: str, two: str) -> None:
    service = seen.service
    assert service is not None
    query = '{ __type(name: "Series") { name } __schema { queryType { fields { name } } } }'

    async def introspect() -> dict[str, Any]:
        async with service.app.router.lifespan_context(service.app), service.client() as http:
            scene = await Scene.set_up(service, http)
            response = await http.post(
                f"{scene.tenant}/rp-graphql", json={"query": query}, headers=scene.headers(ADA)
            )
            return response.json()["data"]

    data = asyncio.run(introspect())
    assert data["__type"] == {"name": "Series"}, data
    assert {one, two} <= {f["name"] for f in data["__schema"]["queryType"]["fields"]}, data


@then(parsers.parse('the page omits the book "{name}"'))
def _omits(world: World, seen: Seen, name: str) -> None:
    page = seen.answer["data"]["bookPage"]
    assert {i["id"] for i in page["items"]} == set(world.books.values()) - {world.books[name]}


@then("the read by IRI is null with the problem the HTTP API answers for it")
def _null_with_problem(seen: Seen) -> None:
    assert seen.answer["data"]["book"] is None, seen.answer
    (error,) = seen.answer["errors"]
    assert error["extensions"]["problem"] == seen.responses[0].json(), "REST's own problem"


@then("the book is answered, the author is null and the error names the author's path")
def _hidden_author(seen: Seen) -> None:
    assert seen.answer["data"]["book"]["id"] == seen.book, seen.answer
    assert seen.answer["data"]["book"]["written_by"] is None, "the author is hidden"
    assert failures(seen) == [(["book", "written_by"], 403)], seen.answer


@then("both are answered not found, alike")
def _not_found(seen: Seen) -> None:
    hidden, absent = seen.responses
    assert (hidden.status_code, absent.status_code) == (404, 404), hidden.text
    assert problem_of(hidden) == problem_of(absent), "nothing tells the two apart"


@then("both name the same two books")
def _same_books(world: World, seen: Seen) -> None:
    listed = {i["id"] for i in seen.responses[0].json()["items"]}
    assert listed == set(world.books.values()) - {world.books["b1"]}, "two of three"
    assert {i["id"] for i in seen.answer["data"]["bookPage"]["items"]} == listed, seen.answer


@then(parsers.re(r"the response is (?P<answer>.+)$"))
def _answered(world: World, seen: Seen, answer: str) -> None:
    body = seen.answer
    if answer == "the schema":
        assert list(body) == ["data"], body
        assert body["data"]["__schema"]["queryType"], body
    elif answer.startswith("an error and no data"):
        _error_no_data(seen)
        if answer.endswith("nothing read"):
            sent = world.store.sent("query")[seen.queries :]
            assert not [q for q in sent if "bibo/Book" in q], "no page query ran"
    elif answer == "the third aggregate null, a bad query":
        items = body["data"]["bookPage"]["items"]
        assert [i["written_by"] for i in items] == [None, None], body
        assert {status for _, status in failures(seen)} == {400}, body
    else:
        assert body["data"] == {"bookPage": None}, body
        assert failures(seen) == [(["bookPage"], 400)], body


@then("the page is empty and no other statement runs")
def _empty(world: World, seen: Seen) -> None:
    assert seen.answer == {"data": {"bookPage": {"total": 0, "items": []}}}, "no match"
    _no_change(world, seen)
