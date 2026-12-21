"""The gated SPARQL route (gated-sparql-graphql D-5): its protocol forms, media types, limits and headers.

The scenarios of ``rp-sparql-surface`` (who is admitted, the dataset, the refused queries) run in
``tests/feature/gated_sparql.feature``; this module proves what the route adds to the gated call.
"""

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import pytest

from rdf_persistence import ToolkitSettings
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import SparqlSettings
from rdf_persistence.core.domain.media import JSON
from tests.scene import Scene
from tests.toy_service import ADA, ToyService, assert_problem

pytestmark = pytest.mark.spec("rp-sparql-surface")

RESULTS = "application/sparql-results+json"
BOOKS = "SELECT ?b WHERE { ?b a ?t }"
FORM = "application/x-www-form-urlencoded"
QUERY = "application/sparql-query"
MAX_QUERY_BYTES = 200


@dataclass
class Served:
    scene: Scene
    http: httpx.AsyncClient

    @property
    def path(self) -> str:
        return f"{self.scene.tenant}/rp-sparql"

    def headers(self, **extra: str) -> dict[str, str]:
        return self.scene.headers(ADA, **extra)


@pytest.fixture
async def served() -> AsyncIterator[Served]:
    sparql = SparqlSettings(enabled=True, max_query_bytes=MAX_QUERY_BYTES)
    toy = ToyService(toolkit=ToolkitSettings(sparql=sparql))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield Served(await Scene.set_up(toy, http), http)


async def test_a_get_is_answered_as_sparql_results_that_are_not_cached(served: Served) -> None:
    response = await served.http.get(
        served.path, params={"query": BOOKS}, headers=served.headers()
    )  # TC-1.6-1
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith(RESULTS), "the results' media type"
    assert response.headers["cache-control"] == "no-store", "an answer is never cached"
    assert json.loads(response.text)["results"]["bindings"], "the book is found"


@pytest.mark.parametrize(
    ("content_type", "body"),
    [
        pytest.param(QUERY, BOOKS, id="sparql-query"),
        pytest.param(FORM, urlencode({"query": BOOKS}), id="form"),
    ],
)
async def test_a_post_answers_as_the_get_does(
    served: Served, content_type: str, body: str
) -> None:  # TC-1.6-2
    asked = await served.http.get(served.path, params={"query": BOOKS}, headers=served.headers())
    response = await served.http.post(
        served.path, content=body, headers=served.headers(**{"Content-Type": content_type})
    )
    assert response.status_code == 200, response.text
    assert response.text == asked.text, "the same answer as the GET"


async def test_a_post_of_another_media_type_is_415(served: Served) -> None:  # TC-1.6-3
    response = await served.http.post(
        served.path, json={"query": BOOKS}, headers=served.headers(**{"Content-Type": JSON})
    )
    assert_problem(response, 415, "unsupported-media-type")


async def test_a_query_over_the_size_is_413_by_body_and_by_get_text(
    served: Served,
) -> None:  # TC-1.6-4
    text = "ASK { ?s ?p ?o } #" + "x" * MAX_QUERY_BYTES
    posted = await served.http.post(
        served.path, content=text, headers=served.headers(**{"Content-Type": QUERY})
    )
    got = await served.http.get(served.path, params={"query": text}, headers=served.headers())
    assert_problem(posted, 413, "payload-too-large")
    assert_problem(got, 413, "payload-too-large")


@pytest.mark.parametrize("name", ["default-graph-uri", "named-graph-uri"])
@pytest.mark.parametrize("where", ["query-string", "form"])
async def test_a_request_that_names_the_dataset_is_refused(
    served: Served, name: str, where: str
) -> None:  # TC-1.6-5
    graph = {name: "urn:x:g"}
    if where == "query-string":
        response = await served.http.get(
            served.path, params={"query": BOOKS, **graph}, headers=served.headers()
        )
    else:
        response = await served.http.post(
            served.path,
            content=urlencode({"query": BOOKS, **graph}),
            headers=served.headers(**{"Content-Type": FORM}),
        )
    problem = assert_problem(response, 400, "bad-query")
    assert problem.detail == "the service names the dataset", "the detail names the reason"


async def test_the_route_is_not_in_the_openapi_document(served: Served) -> None:
    paths = served.scene.service.app.openapi()["paths"]
    assert not [p for p in paths if p.endswith("rp-sparql")], "SPARQL's protocol is its contract"
