"""The GraphQL route (gated-sparql-graphql D-9): its protocol, its refusals and what an error says.

The scenarios of ``rp-graphql-surface`` run in ``tests/feature/graphql_read.feature``; this module
proves what the route adds to ``graphql_calls.execute``.
"""

import logging
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
import pytest

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.api.entrypoints.graphql_routes import MISSING_GRAPHQL
from rdf_persistence.core.domain.media import CONTENT_TYPE, JSON
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.aggregate_reads import READ_GRAPH
from rdf_persistence.testkit import FakeStore
from tests.scene import NIL, Scene, problem_of
from tests.toy_service import ADA, OMAR, ToyService, assert_problem

pytestmark = pytest.mark.spec(
    "rp-graphql-surface", "A read-only GraphQL endpoint serves the schema's aggregates"
)

MAX_QUERY_BYTES = 200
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
async def served() -> AsyncIterator[Served]:
    graphql = GraphqlSettings(enabled=True, max_query_bytes=MAX_QUERY_BYTES)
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


async def test_an_unexpected_error_says_nothing_and_is_logged_once(
    served: Served, caplog: pytest.LogCaptureFixture
) -> None:  # TC-2.5-5
    store = served.scene.service.store
    assert isinstance(store, BreakingStore)
    store.breaks_on = fill(READ_GRAPH, graph=term(graph_iri(served.scene.book_iri)))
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
