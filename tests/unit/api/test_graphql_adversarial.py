"""Adversarial tests of the GraphQL surface (gated-sparql-graphql D-8, D-9, the error matrix).

Everything goes over HTTP, as a hostile client would send it.
"""

import asyncio
import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.testkit import FakeStore
from tests.feature.protected_slots_steps import policy_with
from tests.scene import Scene, ban_reading
from tests.toy_service import ADA, DUNE_BODY, RITA, ToyService

pytestmark = pytest.mark.spec("rp-graphql-surface", "GraphQL bounds what a request costs")

ACCESS = pytest.mark.spec(
    "rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API"
)
SECRET = "s3cr3t-http://fuseki.internal:3030"
# generous for a shared machine; a request that holds the event loop this long is a denial of service
SECONDS = 3.0
# printable text and the characters a parser, a URL or an encoder trips on
TEXT = st.text(max_size=40) | st.sampled_from(
    ["", " ", "\x00", "a\nb", "lib:", ":", "<>", '"}', "http://[", "a" * 5000, "%00", "\U0001f4a5"]
)


class DownStore(FakeStore):
    down = False
    fails = "GRAPH <"  # the queries a store that is down refuses: those that hold this text
    refused = 0

    async def query(self, dataset: str, sparql: str, *args, **kwargs):
        if self.down and self.fails in sparql:
            self.refused += 1
            raise StoreUnavailable(SECRET)
        return await super().query(dataset, sparql, *args, **kwargs)


class World:
    who = ADA  # the caller of ``send`` and ``rest``; ``made`` is always ada's

    def __init__(self, rules: AccessPolicy | None = None, **limits: int) -> None:
        self.loop = asyncio.new_event_loop()
        self.store = DownStore()
        settings = ToolkitSettings(graphql=GraphqlSettings(enabled=True, **limits))
        self.service = ToyService(store=self.store, toolkit=settings, rules=rules)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.run(self.lifespan.__aenter__())
        self.http = self.service.client()
        self.scene = self.run(Scene.set_up(self.service, self.http))

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    def send(self, body: Any = None, content: bytes | None = None) -> httpx.Response:
        headers = {**self.scene.headers(self.who), "Content-Type": "application/json"}
        url = f"{self.scene.tenant}/rp-graphql"
        if content is None:
            return self.run(self.http.post(url, json=body, headers=headers))
        return self.run(self.http.post(url, content=content, headers=headers))

    def ask(self, query: str, variables: Any = None, **extra: Any) -> dict[str, Any]:
        response = self.send({"query": query, "variables": variables, **extra})
        assert response.status_code == 200, response.text
        return response.json()

    def rest(self, path: str, **params: str) -> httpx.Response:
        url = f"{self.scene.tenant}/{path}"
        response = self.run(self.http.get(url, params=params, headers=self.scene.headers(self.who)))
        assert response.status_code in (200, 400), response.text
        return response

    def rest_one(self, kind: str, iri: str) -> dict[str, Any]:
        response = self.rest(f"{kind}/{iri.rsplit('/', 1)[1]}")
        assert response.status_code == 200, response.text
        return response.json()

    def made(self, kind: str, body: dict[str, Any]) -> str:
        url = f"{self.scene.tenant}/{kind}"
        response = self.run(self.http.post(url, json=body, headers=self.scene.headers(ADA)))
        assert response.status_code == 201, response.text
        return response.json()["id"]


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


@pytest.fixture(scope="module")
def shared() -> Iterator[World]:
    """One world for the property tests, which only read."""
    made = World()
    yield made
    made.close()


def client_errors_only(answer: dict[str, Any]) -> None:
    """No error of ``answer`` is the toolkit's fault: no internal error, no 5xx problem."""
    for error in answer.get("errors", []):
        assert error["message"] != "Internal error", answer
        assert error.get("extensions", {}).get("problem", {}).get("status", 400) < 500, answer


def timed(world: World, query: str) -> tuple[float, httpx.Response]:
    assert len(query.encode()) < 16_300, "within max_query_bytes"
    started = time.monotonic()
    response = world.send({"query": query})
    return time.monotonic() - started, response


# --- leaks ----------------------------------------------------------------------------------------

PROTECTED = {
    "published": ("2020-01-01", "published"),
    "written_by": (None, "written_by { label }"),
}


@ACCESS
@pytest.mark.parametrize("slot", PROTECTED)
def test_a_protected_slot_shows_by_no_graphql_path(slot: str) -> None:
    world = World(rules=policy_with(slot))
    world.who = RITA  # a reader, no cataloguer: the slot is hidden from her
    try:
        author = world.made("authors", {"label": "Hidden Hand", "description": "Writes."})
        value = PROTECTED[slot][0] or author
        book = world.made("books", {**DUNE_BODY, "label": "guarded", slot: value})
        served = world.rest_one("books", book)
        assert served["label"] == "guarded", served
        assert slot not in served, "REST hides it: the premise"
        selection = PROTECTED[slot][1]
        filtered = 'bookPage(where: {label: {in: ["guarded"]}})'
        answer = world.ask(
            f'{{ book(id: "{book}") {{ {selection} }} {filtered} {{ items {{ {selection} }} }} }}'
        )
        assert answer["data"] == {
            "book": {slot: None},
            "bookPage": {"items": [{slot: None}]},
        }, answer
        assert "Hidden Hand" not in str(answer), answer
        assert "2020-01-01" not in str(answer), answer
    finally:
        world.close()


@ACCESS
@pytest.mark.parametrize("slot", ["published", "written_by"])
def test_a_filter_on_a_protected_slot_tells_no_more_than_rest_s(slot: str) -> None:
    world = World(rules=policy_with(slot))
    world.who = RITA
    try:
        author = world.made("authors", {"label": "a", "description": "Writes."})
        value = "2020-01-01" if slot == "published" else author
        world.made("books", {**DUNE_BODY, "label": "guarded", slot: value})
        rest = world.rest("books", **{slot: value})
        answer = world.ask(
            f'{{ bookPage(where: {{{slot}: {{in: ["{value}"]}}}}) {{ total items {{ label }} }} }}'
        )
        if rest.status_code == 200:
            assert answer["data"]["bookPage"]["total"] == rest.json()["total"], answer
        else:
            assert answer["errors"][0]["extensions"]["problem"]["status"] == rest.status_code
    finally:
        world.close()


@ACCESS
def test_a_prohibited_book_leaks_through_no_total_reference_or_error(world: World) -> None:
    hidden = world.made("books", {**DUNE_BODY, "label": "Forbidden Title"})
    follower = world.made("books", {**DUNE_BODY, "label": "next", "sequel_of": hidden})
    world.run(ban_reading(world.scene, hidden))
    answer = world.ask(
        f'{{ probe: bookPage(where: {{label: {{in: ["Forbidden Title"]}}}})'
        " { total items { label } }"
        f' all: bookPage {{ total }} book(id: "{follower}") {{ sequel_of {{ label version }} }}'
        f' direct: book(id: "{hidden}") {{ label }} }}'
    )
    assert answer["data"]["probe"] == {"total": 0, "items": []}, answer
    assert answer["data"]["all"] == {"total": 2}, answer
    assert answer["data"]["book"] == {"sequel_of": None}, answer
    assert answer["data"]["direct"] is None, answer
    assert "Forbidden Title" not in str(answer), answer


def test_a_store_that_is_down_is_a_503_that_names_nothing(world: World) -> None:  # matrix
    world.store.down = True
    response = world.send({"query": f'{{ book(id: "{world.scene.book_iri}") {{ label }} }}'})
    assert SECRET not in response.text, "the store's text never leaves"
    statuses = (
        [response.status_code]
        if response.status_code != 200
        else [e["extensions"]["problem"]["status"] for e in response.json()["errors"]]
    )
    assert statuses == [503], response.text


def test_a_store_that_goes_down_after_the_check_is_a_503_on_each_field(world: World) -> None:
    other = world.made("books", {**DUNE_BODY, "label": "other"})
    world.store.down, world.store.fails = True, "VALUES ?g"  # the read of many graphs
    answer = world.ask(
        f'{{ a: book(id: "{world.scene.book_iri}") {{ id }} b: book(id: "{other}") {{ id }} }}'
    )
    assert answer["data"] == {"a": None, "b": None}, answer
    problems = {e["path"][0]: e["extensions"]["problem"]["status"] for e in answer["errors"]}
    assert problems == {"a": 503, "b": 503}, answer
    assert SECRET not in str(answer), "the store's text never leaves"
    assert world.store.refused == 1, "a store that is down is asked once, not once per field"


# --- what a stored value does to serialisation -----------------------------------------------------


@pytest.mark.spec(
    "rp-graphql-surface", "A read-only GraphQL endpoint serves the schema's aggregates"
)
def test_language_strings_are_served_as_rest_serves_them(world: World) -> None:
    value = [{"@value": "Wort", "@language": "de"}, {"@value": "word", "@language": "en"}]
    term = world.made(
        "terms",
        {"label": "t", "description": "d", "term_labels": value, "definition": value[0]},
    )
    rest = world.rest_one("terms", term)
    answer = world.ask(f'{{ term(id: "{term}") {{ term_labels definition }} }}')
    assert answer == {"data": {"term": {k: rest[k] for k in ("term_labels", "definition")}}}, answer


@pytest.mark.spec(
    "rp-graphql-surface", "A read-only GraphQL endpoint serves the schema's aggregates"
)
@pytest.mark.parametrize("number", [2**31 - 1, 2**31, 3_000_000_000, 2**53 + 1, -(2**31) - 1])
def test_an_integer_of_any_size_is_the_number_rest_serves(world: World, number: int) -> None:
    chapter = {**DUNE_BODY["chapters"][0], "number": number}
    book = world.made("books", {**DUNE_BODY, "label": "long", "chapters": [chapter]})
    assert world.rest_one("books", book)["chapters"][0]["number"] == number, "the premise"
    answer = world.ask(f'{{ book(id: "{book}") {{ chapters {{ number }} }} }}')
    assert answer == {"data": {"book": {"chapters": [{"number": number}]}}}, answer


# --- variables and operation names -----------------------------------------------------------------


@pytest.mark.parametrize("name", ["Nope", "", None, "a" * 5000])
def test_an_operation_name_that_selects_nothing_runs_nothing(
    world: World, name: str | None
) -> None:
    answer = world.ask("query A { __typename } query B { __typename }", operationName=name)
    assert list(answer) == ["errors"], answer
    client_errors_only(answer)


@pytest.mark.parametrize(
    "body",
    [
        b'{"query": "{ book(id: \\"\\ud800\\") { id } }"}',
        b'{"query": "query($i: ID!) { book(id: $i) { id } }", "variables": {"i": "\\ud800"}}',
        b'{"query": "{ __typename }", "operationName": "\\ud800"}',
        b'{"query": "{ __typename }", "variables": ' + b'{"a":' * 3000 + b"1" + b"}" * 3001,
        b'{"query": "{ __typename }", "variables": [1]}',
        b'{"query": 1}',
        b"\xff\xfe",
    ],
)
def test_a_hostile_body_is_never_a_500(world: World, body: bytes) -> None:
    response = world.send(content=body)
    assert response.status_code < 500, response.text
    if response.status_code == 200:
        client_errors_only(response.json())


@given(iri=TEXT, value=TEXT)
def test_any_id_and_condition_text_is_answered_without_an_internal_error(
    shared: World, iri: str, value: str
) -> None:
    answer = shared.ask(
        "query($i: ID!, $v: String!) { book(id: $i) { id }"
        " equal: bookPage(where: {label: {in: [$v]}}) { total }"
        " part: bookPage(where: {label: {contains: [$v]}}) { total }"
        " reference: bookPage(where: {written_by: {in: [$i]}}) { total }"
        " ids: bookPage(ids: [$i]) { total } held: bookPage(held_by: $i) { total }"
        " q: bookPage(q: $v, q_in: [$v]) { total } cursor: bookPage(cursor: $v) { total } }",
        {"i": iri, "v": value},
    )
    client_errors_only(answer)


@given(limit=st.integers(-(2**31), 2**31 - 1), offset=st.integers(-(2**31), 2**31 - 1))
def test_any_page_bounds_are_answered_without_an_internal_error(
    shared: World, limit: int, offset: int
) -> None:
    answer = shared.ask(f"{{ bookPage(limit: {limit}, offset: {offset}) {{ items {{ id }} }} }}")
    client_errors_only(answer)


# --- cost within 16 KiB ----------------------------------------------------------------------------


def repeated(piece: str, frame: str, budget: int = 16_000) -> str:
    """``frame`` with its ``%s`` filled by ``piece`` (``{n}`` numbered) up to ``budget`` bytes."""
    parts, size, n = [], len(frame), 0
    while size + len(part := piece.replace("{n}", str(n))) + 1 < budget:
        parts.append(part)
        size += len(part) + 1
        n += 1
    return frame % " ".join(parts)


@pytest.mark.parametrize(
    ("piece", "frame"),
    [
        pytest.param("id", '{ book(id: "BOOK") { %s } }', id="one-field-repeated"),
        pytest.param("a{n}:id", '{ book(id: "BOOK") { %s } }', id="aliases"),
        pytest.param(
            "chapters{number}", '{ book(id: "BOOK") { %s } }', id="one-nested-field-repeated"
        ),
        pytest.param(
            "c{n}:chapters{notes{text}}", '{ book(id: "BOOK") { %s } }', id="nested-aliases"
        ),
        pytest.param("...F", '{ book(id: "BOOK") { %s } } fragment F on Book{id}', id="spreads"),
        pytest.param("nope{n}", "{ %s }", id="unknown-fields"),
    ],
)
def test_amplification_within_the_body_limit_is_answered_quickly(
    world: World, piece: str, frame: str
) -> None:
    query = repeated(piece, frame.replace("BOOK", world.scene.book_iri))
    seconds, response = timed(world, query)
    print(f"{seconds:.2f} s, {len(response.content)} bytes")
    assert response.status_code == 200, response.text[:500]
    assert seconds < SECONDS, f"{seconds:.1f} s for one request, on the event loop"


@pytest.mark.parametrize("banned", [False, True], ids=["read", "hidden"])
def test_aliases_times_page_items_stay_bounded(world: World, banned: bool) -> None:
    """Aliases of a reference on each of a page's items are refused before the page is read."""
    author = world.made("authors", {"label": "h", "description": "Writes."})
    world.made("books", {**DUNE_BODY, "label": "e", "written_by": author})
    if banned:
        world.run(ban_reading(world.scene, author))
    query = repeated("a{n}:written_by{id}", "{ bookPage(limit: 100) { items { %s } } }")
    world.ask("{ __typename }")
    before = len(world.store.sent("query"))
    world.ask("{ __typename }")
    gate = len(world.store.sent("query")) - before
    before = len(world.store.sent("query"))
    answer = world.ask(query)
    assert list(answer) == ["errors"], str(answer)[:500]
    assert [e["message"] for e in answer["errors"]] == ["the query selects more than 200 fields"]
    assert len(world.store.sent("query")) - before == gate, "the gate's reads only"


def test_an_exponential_introspection_is_refused(world: World) -> None:
    """Within ``INTROSPECTION_DEPTH`` the list nesting is still bounded, by graphql-core's own rule."""
    inner = "name"
    for _ in range(6):  # __schema.types, then fields.type six times: depth 15, under 200 bytes
        inner = f"fields {{ type {{ {inner} }} }}"
    seconds, response = timed(world, f"{{ __schema {{ types {{ {inner} }} }} }}")
    assert list(response.json()) == ["errors"], response.text[:500]
    assert seconds < 1


def test_a_fragment_fan_out_over_root_fields_is_refused(world: World) -> None:
    bomb = "".join(f"fragment f{n} on Query {{ ...f{n + 1} ...f{n + 1} }} " for n in range(60))
    seconds, response = timed(world, f"{bomb} fragment f60 on Query {{ __typename }} {{ ...f0 }}")
    assert "root fields" in response.json()["errors"][0]["message"], response.text[:500]
    assert seconds < 1


def test_a_cycle_hidden_behind_an_unused_fragment_is_refused(world: World) -> None:
    answer = world.ask("fragment A on Book { sequel_of { ...A } } { __typename }")
    assert list(answer) == ["errors"], answer


@ACCESS
def test_an_agent_the_policy_does_not_name_is_403(world: World) -> None:  # matrix
    token = world.service.signer.issue(sub=ADA, extra={"act": {"sub": "agent-z"}})
    response = world.run(
        world.http.post(
            f"{world.scene.tenant}/rp-graphql",
            json={"query": "{ bookPage { total } }"},
            headers={"Authorization": f"Bearer {token}"},
        )
    )
    assert response.status_code == 403, response.text
