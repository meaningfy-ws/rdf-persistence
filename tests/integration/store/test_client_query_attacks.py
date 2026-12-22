"""Predicates a stock Fuseki answers by code, from values the query never names (D-31)."""

import json
import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import RDF, RDFS, Graph, URIRef

from rdf_persistence.core.domain.client_query import check_client_query
from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.persistence.adapters.fuseki import FusekiStore

pytestmark = pytest.mark.spec(
    "rp-sparql-surface", "Gated SPARQL runs only a checked subset of queries", "a refused query"
)

RESULTS_JSON = "application/sparql-results+json"
GRAPH = "urn:rp:test:g"
GEO = "http://www.opengis.net/ont/geosparql#"
WGS84 = "http://www.w3.org/2003/01/geo/wgs84_pos#"
SERVED = frozenset({str(RDF.type), f"{GEO}hasDefaultGeometry"})  # not asWKT, lat, long or rdf:_1
DATA = f"""
<urn:rp:test:bag> a <{RDF.Bag}> ; <{RDF["_1"]}> "hidden-value" .
<urn:rp:test:place> <{WGS84}lat> 12.25 ; <{WGS84}long> 47.5 .
<urn:rp:test:feature> <{GEO}hasDefaultGeometry> <urn:rp:test:geometry> .
<urn:rp:test:geometry> <{GEO}asWKT> "POINT(47.5 12.25)"^^<{GEO}wktLiteral> .
"""


@pytest.fixture
async def dataset(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    await store.put_graph(name, URIRef(GRAPH), Graph().parse(data=DATA, format="turtle"))
    yield name
    await store.drop_dataset(name)


async def answered(store: FusekiStore, dataset: str, text: str) -> list[str]:
    """The values of ``?v`` the store answers to what is written for ``text``; none when refused."""
    try:
        _, sent = check_client_query(text, served_predicates=SERVED)
    except QueryRefused:
        return []
    body, _ = await store.query_within(
        dataset,
        sent,
        graphs=[GRAPH],
        accept=RESULTS_JSON,
        timeout_seconds=30,
        max_bytes=10**6,
    )
    return sorted(row["v"]["value"] for row in json.loads(body)["results"]["bindings"])


async def test_a_geosparql_predicate_tells_no_refused_coordinate(store, dataset):
    """Fuseki computes geo:sfWithin from asWKT, lat and long, which the query never names."""

    def within(west: int, south: int) -> str:
        east, north = west + 1, south + 1
        ring = f"{west} {south},{east} {south},{east} {north},{west} {north},{west} {south}"
        return f'SELECT ?v {{ ?v <{GEO}sfWithin> "POLYGON(({ring}))"^^<{GEO}wktLiteral> }}'

    right = await answered(store, dataset, within(47, 12))
    wrong = await answered(store, dataset, within(10, 10))
    assert right == wrong, "a right guess of a refused coordinate is confirmed"


async def test_rdfs_member_reads_no_refused_predicate(store, dataset):
    """Jena runs rdfs:member as a property function over every rdf:_n of a container."""
    text = f"SELECT ?v {{ <urn:rp:test:bag> <{RDFS.member}> ?v }}"
    assert await answered(store, dataset, text) == []
