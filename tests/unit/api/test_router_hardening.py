"""What the review of the router found, as requests (PD-14b): strict bodies, bounded bodies, every error a problem."""

import json
import logging
from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from rdflib import RDF, Literal

from rdf_persistence import Page
from rdf_persistence.api.entrypoints import catalogue_routes
from rdf_persistence.api.services.plain_bodies import PlainBodies
from rdf_persistence.core.domain.exceptions import BadQuery, SparqlError
from rdf_persistence.core.domain.media import JSON, JSON_LD, NDJSON, TURTLE
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.domain.layout import graph_iri, system_database_name
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.schema.services import vocabulary as v
from tests.logs import attributes, records_of
from tests.scene import PROBLEMS, Scene, problem_of
from tests.toy import SETTINGS
from tests.toy_service import DUNE_BODY, TENANT_BODY, ToyService, principal_of, store_scan

pytestmark = pytest.mark.spec("rp-service-api", confidence="medium")

RP = "https://meaningfy.ws/ns/rdf-persistence#"
ODRL = "http://www.w3.org/ns/odrl/2/"
SECRET = "SECRET-FILE-KEY"
SMALL = 4096
LD_HEADER = {"Content-Type": JSON_LD}


async def slug_of(response: httpx.Response, status: int) -> str:
    assert response.status_code == status, response.text
    return problem_of(response).type.removeprefix(PROBLEMS)


# --- internal slots ---------------------------------------------------------------------------


@pytest.mark.parametrize("media_type", [JSON, JSON_LD, TURTLE])
async def test_a_stored_file_key_is_in_no_representation_and_no_listing(scene, media_type) -> None:
    kit = scene.service.kit
    scan = await store_scan(kit, scene.tenant_iri, principal_of("ada"), file_key=SECRET)
    location = f"{scene.tenant}/scans/{scan.id.rsplit('/', 1)[-1]}"
    one = await scene.http.get(location, headers=scene.headers("ada", Accept=media_type))
    assert one.status_code == 200, one.text
    assert SECRET not in one.text, f"{media_type} shows the key"
    assert "fileKey" not in one.text, f"{media_type} shows the predicate"
    listing = await scene.http.get(f"{scene.tenant}/scans", headers=scene.headers("ada"))
    assert SECRET not in listing.text, "and neither does a listing"


# --- stored data that cannot be shown ---------------------------------------------------------


@pytest.mark.spec(
    "rp-observability", "Log records carry a constant message and conventional attributes"
)
async def test_a_read_of_invalid_stored_data_is_a_problem_logged_once_without_the_value(
    scene, caplog
) -> None:
    store, graph = scene.service.store, term(graph_iri(scene.book_iri))
    old = Literal(DUNE_BODY["description"]).n3()
    new = Literal("stored-tenant-text", datatype=RDF.JSON).n3()
    for database in await store.list_datasets():
        await store.update(
            database,
            f"DELETE {{ GRAPH {graph} {{ ?s ?p {old} }} }} INSERT {{ GRAPH {graph} {{ ?s ?p {new} }} }} "
            f"WHERE {{ GRAPH {graph} {{ ?s ?p {old} }} }}",
        )
    with caplog.at_level(logging.DEBUG):
        response = await scene.http.get(scene.book, headers=scene.headers("ada"))
    assert await slug_of(response, 500) == "internal-error", response.text
    [record] = records_of(caplog, "answer-internal-error")
    assert attributes(record)["error.type"].endswith(".StoredDataInvalid"), "the error's type"
    logged = caplog.text + "".join(str(vars(r)) for r in caplog.records)
    assert "stored-tenant-text" not in logged + response.text, "no record and no answer quotes it"


@pytest.mark.spec(
    "rp-observability", "Log records carry a constant message and conventional attributes"
)
async def test_a_stream_that_invalid_stored_data_stops_hands_no_value_to_the_log_or_the_server(
    scene, caplog, monkeypatch
) -> None:
    monkeypatch.setattr(catalogue_routes, "PAGE", 1)  # X1
    books, headers = f"{scene.tenant}/books", scene.headers("ada", Accept=NDJSON)
    await scene.http.post(books, json={**DUNE_BODY, "label": "Emma"}, headers=scene.headers("ada"))
    whole = (await scene.http.get(books, headers=headers)).text.splitlines()
    last = json.loads(whole[-1])
    graph, label = term(graph_iri(last["iri"])), Literal(last["label"]).n3()
    invalid = Literal("stored-tenant-text", datatype=RDF.JSON).n3()
    for database in await scene.service.store.list_datasets():
        await scene.service.store.update(
            database,
            f"DELETE {{ GRAPH {graph} {{ ?s ?p {label} }} }} "
            f"INSERT {{ GRAPH {graph} {{ ?s ?p {invalid} }} }} "
            f"WHERE {{ GRAPH {graph} {{ ?s ?p {label} }} }}",
        )
    server = httpx.ASGITransport(app=scene.service.app, raise_app_exceptions=True)
    with caplog.at_level(logging.DEBUG):
        cut = await scene.http.get(books, headers=headers)
        async with httpx.AsyncClient(transport=server, base_url="http://test") as http:
            with pytest.raises(RuntimeError) as raised:
                await http.get(books, headers=headers)
    assert cut.text.splitlines() == whole[:-1], "the lines sent stay sent, and none reports it"
    [record, _] = records_of(caplog, "stream-listing")
    assert attributes(record)["error.type"].endswith(".StoredDataInvalid"), "the error's type"
    logged = caplog.text + "".join(str(vars(r)) for r in caplog.records)
    assert "stored-tenant-text" not in logged, "no message, attribute or traceback quotes it"
    link: BaseException | None = raised.value
    while link is not None:  # a context that ``from None`` hides is still handed over
        assert "stored-tenant-text" not in str(link), "no error the server gets quotes it"
        link = link.__cause__ or link.__context__


# --- nodes the aggregate does not own ---------------------------------------------------------


@pytest.mark.spec(
    "rp-iri-policy", "Only IRIs the policy would mint are accepted", confidence="medium"
)
async def test_the_tenant_root_cannot_plant_an_aggregate_in_the_meta_graph(scene) -> None:
    root = await scene.http.get(scene.tenant, headers=scene.headers("ada", Accept=JSON_LD))
    planted = {
        "@id": f"{scene.tenant_iri}/books/{uuid4()}",
        "@type": "Book",
        "label": "Planted",
        "description": "d",
    }
    body = {**root.json(), "http://schema.org/hasPart": planted}
    response = await scene.http.put(
        scene.tenant,
        content=json.dumps(body),
        headers=scene.headers("ada", **{"If-Match": scene.root_etag}, **LD_HEADER),
    )
    assert await slug_of(response, 422) == "invalid-body", response.text


# --- bounded bodies ---------------------------------------------------------------------------


@pytest.fixture
async def small() -> AsyncIterator[ToyService]:
    toy = ToyService(max_body_bytes=SMALL)
    async with toy.app.router.lifespan_context(toy.app):
        yield toy


async def test_a_declared_length_over_the_bound_is_a_413_before_the_body_is_read(small) -> None:
    async with small.client() as http:
        made = await http.post("/libraries", json=TENANT_BODY, headers=small.bearer("ada"))
        path = made.headers["location"]
        response = await http.post(
            f"{path}/books",
            content=b"{}",
            headers={**small.bearer("ada"), "Content-Type": JSON, "Content-Length": str(SMALL + 1)},
        )
    assert await slug_of(response, 413) == "payload-too-large", response.text


async def test_a_streamed_body_stops_at_the_bound(small) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        for _ in range(SMALL):  # no Content-Length: the body is counted as it arrives
            yield b" " * 8

    async with small.client() as http:
        made = await http.post("/libraries", json=TENANT_BODY, headers=small.bearer("ada"))
        response = await http.post(
            f"{made.headers['location']}/books",
            content=chunks(),
            headers={**small.bearer("ada"), "Content-Type": JSON},
        )
    assert await slug_of(response, 413) == "payload-too-large", response.text


async def test_a_body_within_the_bound_is_taken(small) -> None:
    async with small.client() as http:
        made = await http.post("/libraries", json=TENANT_BODY, headers=small.bearer("ada"))
        response = await http.post(
            f"{made.headers['location']}/books", json=DUNE_BODY, headers=small.bearer("ada")
        )
    assert response.status_code == 201, response.text


async def test_a_model_body_over_the_bound_is_a_413_too(small) -> None:
    async with small.client() as http:
        response = await http.post(
            "/libraries",
            json={**TENANT_BODY, "label": "x" * SMALL},
            headers=small.bearer("ada"),
        )
    assert await slug_of(response, 413) == "payload-too-large", response.text


async def test_a_body_of_too_many_objects_is_a_413_before_it_is_typed_or_expanded(
    scene, monkeypatch
) -> None:
    reached: list[str] = []

    def spied(name: str, original):
        def wrapper(*args, **kwargs):
            reached.append(name)
            return original(*args, **kwargs)

        return wrapper

    monkeypatch.setattr(  # X2
        PlainBodies, "_plain_document", spied("typed", PlainBodies._plain_document)
    )
    monkeypatch.setattr(  # X2
        PlainBodies, "_triples", staticmethod(spied("expanded", PlainBodies._triples))
    )
    chapters = [{"number": n} for n in range(LimitSettings().max_document_nodes + 1)]
    response = await scene.http.post(
        f"{scene.tenant}/books",
        json={**DUNE_BODY, "chapters": chapters},
        headers=scene.headers("ada"),
    )
    assert await slug_of(response, 413) == "payload-too-large", response.text
    assert reached == [], "the size bound is checked before the body is typed or expanded"


# --- every error is a problem -----------------------------------------------------------------


async def test_a_method_the_route_lacks_is_a_405_problem_with_the_allowed_methods(scene) -> None:
    response = await scene.http.patch(scene.book, json={}, headers=scene.headers("ada"))
    assert await slug_of(response, 405) == "method-not-allowed", response.text
    assert "GET" in response.headers["allow"], "the Allow header survives"


async def test_an_http_exception_of_a_consumer_route_is_a_problem(service, client) -> None:
    @service.app.get("/teapot")
    async def teapot() -> None:
        raise HTTPException(status_code=418, detail="secret detail")

    response = await client.get("/teapot")
    assert response.status_code == 418, response.text
    assert response.headers["content-type"] == "application/problem+json", "a problem"
    assert "secret detail" not in response.text, "no detail for what the caller cannot fix"


async def test_an_unexpected_error_is_a_500_problem_without_detail(service, client) -> None:
    @service.app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret detail")

    response = await client.get("/boom")
    assert response.status_code == 500, response.text
    assert response.headers["content-type"] == "application/problem+json", "a problem"
    assert "secret detail" not in response.text, "no detail for a fault of the service"


# --- the Link header ----------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
async def test_the_link_header_does_not_follow_the_host_header(scene) -> None:
    response = await scene.http.get(scene.book, headers=scene.headers("ada", Host="evil.example"))
    link = response.headers["link"]
    assert "evil.example" not in link, link
    assert link.startswith(f"<{SETTINGS.base}context.jsonld>"), "built from the service's base"


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
@pytest.mark.spec(
    "rp-service-api",
    "The JSON-LD context link is built from the service's base",
    "a forged Host header",
)
async def test_the_link_header_of_a_listing_does_not_follow_the_host_header(scene) -> None:
    response = await scene.http.get(
        f"{scene.tenant}/books", headers=scene.headers("ada", Host="evil.example")
    )
    assert "evil.example" not in response.headers["link"], response.headers["link"]


@pytest.mark.spec(
    "rp-service-api", "Plain JSON by default, RDF serialisations on request", confidence="medium"
)
@pytest.mark.spec(
    "rp-service-api",
    "The JSON-LD context link is built from the service's base",
    "a mounted service",
)
async def test_the_link_header_includes_the_prefix_the_service_is_mounted_under() -> None:
    toy = ToyService(mount="/v1")
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        made = await http.post("/v1/libraries", json=TENANT_BODY, headers=toy.bearer("ada"))
        book = await http.post(
            f"{made.headers['location']}/books", json=DUNE_BODY, headers=toy.bearer("ada")
        )
        link = book.headers["link"]
        context = await http.get("/v1/context.jsonld")
    assert link.startswith(f"<{SETTINGS.base}v1/context.jsonld>"), link
    assert context.status_code == 200, "and the route is where the link says"


# --- server faults are not the caller's ---------------------------------------------------------


async def test_a_sparql_error_from_a_template_is_a_500_without_detail(scene) -> None:
    scene.service.store.on("query", SparqlError("secret detail of a template"), after=0)
    response = await scene.http.get(scene.book, headers=scene.headers("ada"))
    assert await slug_of(response, 500) == "internal-error", response.text
    assert "secret" not in response.text, "no detail"


async def test_a_query_the_store_refuses_is_a_500_without_detail(scene) -> None:
    """The toolkit wrote every query it sends, so a store that finds one malformed is the service's fault."""
    scene.service.store.on("query", BadQuery("secret syntax error at line 3"), after=0)
    response = await scene.http.get(scene.book, headers=scene.headers("ada"))
    assert await slug_of(response, 500) == "internal-error", response.text
    assert "secret" not in response.text, "no detail"


async def test_a_record_the_service_cannot_decode_is_a_500_without_detail(scene) -> None:
    access = f"{scene.tenant_iri}/access"
    await scene.service.store.update(
        system_database_name(SETTINGS.prefix),
        f"INSERT DATA {{ GRAPH <{access}/graph> {{ <{access}> <{v.GRANTS}> [ <{ODRL}target> <{scene.tenant_iri}> ] }} }}",
    )
    response = await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers("ada"))
    assert await slug_of(response, 500) == "internal-error", response.text
    assert "assignee" not in response.text, "no detail of the stored data"


# --- the IRIs of a path -------------------------------------------------------------------------


@pytest.mark.spec("rp-iri-policy", "Only IRIs the policy would mint are accepted")
@pytest.mark.parametrize(
    "aggregate_id",
    [
        "nope",
        pytest.param("898B0B0D-E7B5-4C3D-99E3-DB49565D00AA", id="upper-case-uuid"),
        "00000000",
        "a" * 200,
    ],
)
async def test_an_aggregate_id_that_is_no_uuid_is_a_404_before_any_store_call(
    scene, aggregate_id
) -> None:
    store = scene.service.store
    before = {op: len(store.sent(op)) for op in ("query", "update", "put_graph")}
    response = await scene.http.get(
        f"{scene.tenant}/books/{aggregate_id}", headers=scene.headers("ada")
    )
    assert await slug_of(response, 404) == "not-found", response.text
    assert before == {op: len(store.sent(op)) for op in before}, "the store was not asked"


@pytest.mark.spec("rp-iri-policy", "Only IRIs the policy would mint are accepted")
async def test_a_tenant_id_that_is_no_uuid_is_a_404_before_any_store_call(scene) -> None:
    store = scene.service.store
    before = len(store.sent("query"))
    response = await scene.http.get("/libraries/nope/books", headers=scene.headers("ada"))
    assert await slug_of(response, 404) == "not-found", response.text
    assert before == len(store.sent("query")), "the store was not asked"


@pytest.mark.spec("rp-service-api", "One generic router serves every aggregate type")
async def test_a_create_naming_an_iri_in_the_tenant_is_refused_and_nothing_is_there(scene) -> None:
    chosen = str(uuid4())
    response = await scene.http.post(
        f"{scene.tenant}/books",
        json={**DUNE_BODY, "id": f"{scene.tenant_iri}/books/{chosen}"},
        headers=scene.headers("ada"),
    )
    assert await slug_of(response, 422) == "invalid-body", response.text
    there = await scene.http.get(f"{scene.tenant}/books/{chosen}", headers=scene.headers("ada"))
    assert there.status_code == 404, "the chosen IRI was not used"


# --- the tenant listing asks the store a fixed number of questions -------------------------------


async def queries_of_a_listing(scene: Scene, tenants: int) -> int:
    for _ in range(tenants):
        made = await scene.http.post("/libraries", json=TENANT_BODY, headers=scene.headers("ada"))
        assert made.status_code == 201, made.text
    store = scene.service.store
    before = len(store.sent("query"))
    page = Page.model_validate(
        (await scene.http.get("/libraries", headers=scene.headers("ada"))).json()
    )
    assert page.total >= tenants, "the caller sees what it made"
    return len(store.sent("query")) - before


@pytest.mark.spec("rp-tenancy", confidence="medium")
async def test_listing_tenants_costs_the_same_queries_however_many_there_are(scene) -> None:
    few = await queries_of_a_listing(scene, 1)
    many = await queries_of_a_listing(scene, 4)
    assert few == many, f"{few} queries for few tenants, {many} for many"
    assert many == 1, "one query loads the records"
