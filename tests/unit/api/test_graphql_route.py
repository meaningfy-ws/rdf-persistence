"""The GraphQL route (gated-sparql-graphql D-9): its protocol, its refusals and what an error says.

The scenarios of ``rp-graphql-surface`` run in ``tests/feature/graphql_read.feature``; this module
proves what the route adds to ``graphql_calls.execute``.
"""

import logging
import re
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_routes import MISSING_GRAPHQL
from rdf_persistence.core.domain.media import CONTENT_TYPE, JSON
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.head_reads import READ_GRAPHS
from rdf_persistence.testkit import FakeStore
from tests.scene import NIL, Scene, problem_of
from tests.toy import graph_of
from tests.toy_service import ADA, DUNE_BODY, OMAR, ToyService, assert_problem, principal_of
from tests.unit.api.subclass_issue import store

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A read-only GraphQL endpoint serves the schema's aggregates"
)

MAX_QUERY_BYTES = 200
PAGES = Path(__file__).parents[3] / "docs/modules/ROOT/pages"
LOGGER = "rdf_persistence.api.entrypoints.graphql_routes"


class BreakingStore(FakeStore):
    """A ``FakeStore`` whose query raises an unexpected error for the text ``breaks_on``."""

    breaks_on: str | None = None

    async def query(self, dataset: str, sparql: str, *args, **kwargs):
        if sparql == self.breaks_on:
            raise RuntimeError("secret")
        return await super().query(dataset, sparql, *args, **kwargs)


@dataclass
class Served:
    scene: Scene
    http: httpx.AsyncClient

    @property
    def path(self) -> str:
        return f"{self.scene.tenant}/rp-graphql"

    def headers(self, who: str = ADA, **extra: str) -> dict[str, str]:
        return self.scene.headers(who, **extra)

    async def post(self, query: str, who: str = ADA) -> httpx.Response:
        return await self.http.post(self.path, json={"query": query}, headers=self.headers(who))


@pytest.fixture
async def served(request: pytest.FixtureRequest) -> AsyncIterator[Served]:
    """The toy service with GraphQL on; a test adds GraphQL settings by indirect parameter."""
    extra = getattr(request, "param", {})
    graphql = GraphqlSettings(enabled=True, max_query_bytes=MAX_QUERY_BYTES, **extra)
    toy = ToyService(store=BreakingStore(), toolkit=ToolkitSettings(graphql=graphql))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield Served(await Scene.set_up(toy, http), http)


def book_query(served: Served) -> str:
    return f'{{ book(id: "{served.scene.book_iri}") {{ label }} }}'


async def test_a_query_is_answered_as_json_that_is_not_cached(served: Served) -> None:  # TC-2.5-1
    response = await served.post(book_query(served))
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == JSON, "the answer's media type"
    assert response.headers["cache-control"] == "no-store", "an answer is never cached"
    assert response.json() == {"data": {"book": {"label": "Dune"}}}, "no errors member"


async def test_a_get_is_405(served: Served) -> None:  # TC-2.5-2
    response = await served.http.get(served.path, headers=served.headers())
    assert_problem(response, 405, "method-not-allowed")


async def test_no_token_is_401_before_the_body_is_read(served: Served) -> None:  # TC-2.5-3
    response = await served.http.post(served.path, content="not json")
    assert_problem(response, 401, "invalid-token")


async def test_a_tenant_hidden_from_the_caller_is_404_as_an_absent_one(served: Served) -> None:
    hidden = await served.post("{ __typename }", OMAR)  # TC-2.5-3
    absent = await served.http.post(
        f"{served.scene.tenant.rsplit('/', 1)[0]}/{NIL}1/rp-graphql",
        json={"query": "{ __typename }"},
        headers=served.headers(OMAR),
    )
    assert_problem(hidden, 404, "not-found")
    assert problem_of(hidden) == problem_of(absent), "nothing tells the two apart"


ENTRY = pytest.mark.spec(
    "rp-graphql-surface", "GraphQL reads pass the same access check as the HTTP API"
)


async def grant_mia(served: Served, *grants: Grant, banned: str | None = None) -> None:
    """Make ``grants`` all that mia holds, beside ada's; ``banned`` is what she is forbidden to read."""
    scene, mia = served.scene, principal_of("mia")
    ada = Grant(assignee=principal_of(ADA), target=scene.tenant_iri, role="librarian")
    bans = [Prohibition(assignee=mia, target=banned, action=Action.READ)] if banned else None
    scene.access_etag = await scene.set_grants(GrantSet(grants=[ada, *grants], prohibitions=bans))


def on_the_book(served: Served, action: Action) -> Grant:
    target = graph_of(served.scene.book_iri)
    return Grant(assignee=principal_of("mia"), target=target, action=action)


async def rest_s_refusal(served: Served, path: str) -> tuple[int | None, str, str | None]:
    answer = await served.http.get(path, headers=served.headers("mia"))
    problem = problem_of(answer)
    return problem.status, problem.type, problem.detail


@ENTRY
@pytest.mark.parametrize("action", [Action.READ, Action.MODIFY])
async def test_a_right_on_one_book_alone_reads_that_book(served: Served, action: Action) -> None:
    other = await served.http.post(
        f"{served.scene.tenant}/books", json=DUNE_BODY, headers=served.headers()
    )
    await grant_mia(served, on_the_book(served, action))
    own = await served.post(book_query(served), "mia")
    assert own.json() == {"data": {"book": {"label": "Dune"}}}, own.text
    for field, query, path in (
        ("book", f'{{ book(id: "{other.json()["id"]}") {{ id }} }}', other.headers["location"]),
        ("bookPage", "{ bookPage { total } }", f"{served.scene.tenant}/books"),
    ):
        answer = (await served.post(query, "mia")).json()
        assert answer["data"] == {field: None}, answer
        (error,) = answer["errors"]
        problem = error["extensions"]["problem"]
        said = problem["status"], problem["type"], problem.get("detail")
        assert said == await rest_s_refusal(served, path), "REST's own refusal"


@ENTRY
@pytest.mark.parametrize("holds", ["nothing", "a role that permits nothing", "a book, banned"])
async def test_who_may_read_nothing_gets_the_tenant_s_refusal(served: Served, holds: str) -> None:
    tenant = served.scene.tenant_iri
    if holds == "nothing":
        await grant_mia(served)
    elif holds == "a book, banned":
        await grant_mia(served, on_the_book(served, Action.READ), banned=tenant)
    else:  # reviewer acts only on what is assigned
        await grant_mia(served, Grant(assignee=principal_of("mia"), target=tenant, role="reviewer"))
    refusal = await rest_s_refusal(served, f"{served.scene.tenant}/books")
    for query in (book_query(served), "{ book(", "{ __schema { queryType { name } } }"):
        problem = problem_of(await served.post(query, "mia"))
        assert (problem.status, problem.type, problem.detail) == refusal, query


async def test_the_surface_off_has_no_route() -> None:  # TC-2.5-3
    toy = ToyService()
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        response = await http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": "{ __typename }"},
            headers=scene.headers(ADA),
        )
    assert_problem(response, 404, "not-found")


@pytest.mark.parametrize(
    ("content_type", "body", "status", "slug"),
    [
        pytest.param(JSON, "x" * (MAX_QUERY_BYTES + 1), 413, "payload-too-large", id="too-large"),
        pytest.param("text/plain", "{ x }", 415, "unsupported-media-type", id="media-type"),
        pytest.param(JSON, '[{"query": "{ x }"}]', 422, "invalid-body", id="batch"),
    ],
)
async def test_a_body_that_is_no_request_is_refused_as_rest_refuses_it(
    served: Served, content_type: str, body: str, status: int, slug: str
) -> None:  # TC-2.5-4
    response = await served.http.post(
        served.path, content=body, headers=served.headers(**{CONTENT_TYPE: content_type})
    )
    assert_problem(response, status, slug)


WRITES = pytest.param({"allow_writes": True}, id="writes")


@pytest.mark.parametrize(
    ("served", "status"),
    [
        pytest.param({"allow_writes": True}, 200, id="writes"),
        pytest.param({"allow_deletes": True}, 200, id="deletes-alone"),
        pytest.param({}, 413, id="read-only"),
    ],
    indirect=["served"],
)
async def test_variables_may_be_large_only_with_a_write_setting_on(
    served: Served, status: int
) -> None:
    query = "query($i: ID!) { book(id: $i) { label } }"
    variables = {"i": served.scene.book_iri, "unused": "x" * 100_000}
    response = await served.http.post(
        served.path, json={"query": query, "variables": variables}, headers=served.headers()
    )
    if status == 200:
        assert response.json() == {"data": {"book": {"label": "Dune"}}}, response.text
    else:
        assert_problem(response, status, "payload-too-large")


def padded(comment: str) -> str:
    return f"{{ __typename }} #{comment}"


@pytest.mark.parametrize("served", [WRITES], indirect=True)
@pytest.mark.parametrize(
    ("query", "status"),
    [
        pytest.param(padded("x" * (MAX_QUERY_BYTES - len(padded("")))), 200, id="at-the-limit"),
        pytest.param(padded("x" * MAX_QUERY_BYTES), 413, id="over"),
        pytest.param(padded("é" * (MAX_QUERY_BYTES // 2)), 413, id="over-in-bytes-only"),
    ],
)
async def test_with_writes_on_the_query_text_is_still_bounded_in_bytes(
    served: Served, query: str, status: int
) -> None:
    response = await served.post(query)
    assert response.status_code == status, response.text
    if status == 413:
        assert_problem(response, status, "payload-too-large")


async def test_an_unexpected_error_says_nothing_and_is_logged_once(
    served: Served, caplog: pytest.LogCaptureFixture
) -> None:  # TC-2.5-5
    store = served.scene.service.store
    assert isinstance(store, BreakingStore)
    store.breaks_on = fill(READ_GRAPHS, graphs=term(graph_iri(served.scene.book_iri)))
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        response = await served.post(book_query(served))
    assert response.status_code == 200, response.text
    (error,) = response.json()["errors"]
    assert (error["message"], error["path"]) == ("Internal error", ["book"]), error
    assert error["extensions"]["problem"]["status"] == 500, "the internal-error problem"
    assert error["extensions"]["problem"]["type"].endswith("/internal-error"), error
    assert "secret" not in response.text, "the exception's text never leaves"
    (record,) = [r for r in caplog.records if r.name == LOGGER]
    assert record.exc_info, "logged once, with its exception"


async def test_a_request_error_keeps_graphql_s_message_and_has_no_data(served: Served) -> None:
    response = await served.post("{ book(")
    assert response.status_code == 200, response.text
    assert list(response.json()) == ["errors"], "no data member"
    assert response.json()["errors"][0]["message"].startswith("Syntax Error"), response.text


@pytest.mark.parametrize(
    ("query", "said"),
    [
        pytest.param("{ bookPage { pages } }", "Cannot query field 'pages'", id="field"),
        pytest.param(
            "{ bookPage(orderBy: pages_up) { total } }",
            "Value 'pages_up' does not exist in 'BookOrder' enum",
            id="order",
        ),
        pytest.param(
            '{ bookPage(limit: "two") { total } }',
            'Int cannot represent non-integer value: "two"',
            id="scalar",
        ),
    ],
)
async def test_a_document_the_schema_refuses_answers_errors_and_no_data(
    served: Served, query: str, said: str
) -> None:
    answer = (await served.post(query)).json()
    assert list(answer) == ["errors"], "no data member"
    (error,) = answer["errors"]
    assert error["message"].startswith(said), error
    assert "extensions" not in error, "graphql's own refusal, no problem document"


async def test_an_inactive_tenant_answers_as_rest_s_listing(served: Served) -> None:
    kit, tenant = served.scene.service.kit, served.scene.tenant_iri
    record, version = await kit.tenancy.records.get(tenant)
    record.state = TenantState.DELETING
    await kit.tenancy._sessions.replace_root(
        kit.tenancy.system_database,
        tenant,
        kit.tenancy._toolkit,
        record,
        version,
        store=served.scene.service.store,
    )
    rest = await served.http.get(f"{served.scene.tenant}/books", headers=served.headers())
    answer = await served.post(book_query(served))
    assert_problem(rest, 404, "not-found")
    assert problem_of(answer) == problem_of(rest), "the tenant gate's one answer"


def nulls(value: object) -> bool:
    """Whether an answer has nothing to show somewhere: a ``null`` or an empty list."""
    if isinstance(value, dict):
        return any(nulls(v) for k, v in value.items() if k != "next_cursor")
    return value in (None, []) or (isinstance(value, list) and any(map(nulls, value)))


async def test_every_query_of_the_docs_runs() -> None:
    """The how-to's queries, and the arguments its upgrade note gives for ``filter``, each find something."""
    page = (PAGES / "howto/graphql.adoc").read_text(encoding="utf-8")
    note = (PAGES / "reference/upgrade-notes.adoc").read_text(encoding="utf-8")
    queries = re.findall(r'\{"query": "(.+?)"[,}]', page)
    queries += re.findall(r"\[source,graphql\]\n----\n(.+?)\n----", page, re.DOTALL)
    arguments = re.findall(r"`(where: .+?|orderBy: .+?)`", note)
    assert (len(queries), len(arguments)) == (7, 5), "those the pages show"
    queries += [f"{{ bookPage({asked}) {{ items {{ label }} }} }}" for asked in arguments]

    toy = ToyService(toolkit=ToolkitSettings(graphql=GraphqlSettings(enabled=True)))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        headers = scene.headers(ADA)
        body = {"label": "Frank Herbert", "description": "Writes."}
        author = await http.post(f"{scene.tenant}/authors", json=body, headers=headers)
        written = {"written_by": author.json()["id"], "chapters": [{"number": 1}]}
        for label in ("Dune Messiah", "Children of Dune"):
            book = {"label": label, "description": "A sequel.", **written}
            made = await http.post(f"{scene.tenant}/books", json=book, headers=headers)
            assert made.status_code == 201, made.text
        issue = {"label": "Winter", "description": "Described.", "theme": "snow"}
        await store(scene, "SpecialIssue", issue)
        cursor = None
        for query in queries:
            asked = {
                "query": query.replace("CURSOR", cursor or ""),
                "variables": {"i": made.json()["id"]} if "$i" in query else {},
            }
            answer = await http.post(f"{scene.tenant}/rp-graphql", json=asked, headers=headers)
            data = answer.json()
            assert list(data) == ["data"], f"{query}: {data}"
            assert not nulls(data), f"{query}: {data}"
            cursor = next(iter(data["data"].values())).get("next_cursor") or cursor


async def test_the_route_is_not_in_the_openapi_document(served: Served) -> None:
    paths = served.scene.service.app.openapi()["paths"]
    assert not [p for p in paths if p.endswith("rp-graphql")], "GraphQL's schema is its contract"


def test_enabled_without_the_extra_stops_the_start_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # TC-2.1-3
    monkeypatch.setitem(sys.modules, "graphql", None)  # X5
    with pytest.raises(ImportError) as stopped:
        ToyService(toolkit=ToolkitSettings(graphql=GraphqlSettings(enabled=True)))
    assert str(stopped.value) == MISSING_GRAPHQL, "the message names the extra"
