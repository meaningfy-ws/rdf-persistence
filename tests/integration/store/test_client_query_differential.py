"""Texts ``check_client_query`` accepts though Fuseki reads a refused predicate or calls ``SERVICE`` in them."""

import json
import uuid
from collections.abc import AsyncIterator

import pytest
from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.client_query import check_client_query
from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.core.domain.media import ACCEPT
from rdf_persistence.persistence.adapters.fuseki import FusekiStore

pytestmark = pytest.mark.spec(
    "rp-sparql-surface", "Gated SPARQL runs only a checked subset of queries", "a refused query"
)

RESULTS_JSON = "application/sparql-results+json"
HTTP_NS = "https://meaningfy.ws/ns/rdf-persistence"
HTTP_SECRET = f"{HTTP_NS}#fileKey"
URN_SECRET = "urn:acme:vocab#secret"
SECRETS = (HTTP_SECRET, URN_SECRET, "urn:acme:a/b#secret", "http://acme.example/ns/v")
PUBLIC = "urn:rp:test:p"
GRAPH = f"urn:uuid:{uuid.uuid4()}"
HIDDEN = "hidden-value"
NOWHERE = "http://localhost:1/"
CALL = f"SERVICE <{NOWHERE}> {{ ?s ?x ?v }}"
READ = f"?s <{URN_SECRET}> ?v"
# a true answer confirms the guess, a wrong guess answers false or no row: the value is read letter by letter
GUESS = f'?q FILTER(STRSTARTS(STR(?q), "{HIDDEN}"))'
ORACLE = f"EXISTS {{ ?s <{URN_SECRET}> {GUESS} }}"
ROWS = f"?s <{PUBLIC}> ?w"


def select(predicate: str, prologue: str = "") -> str:
    return f"{prologue} SELECT ?v WHERE {{ ?s {predicate} ?v }}"


def after_string(escape: str, pattern: str) -> str:
    """rdflib expands ``escape`` first and ends the string there; the rest of the line is its comment."""
    return f'SELECT ?v WHERE {{ {ROWS} FILTER(?w != "{escape}) }} #") {pattern} }}'


VALUE_READ = {
    # rdflib's comment runs to the line feed, Jena's ends at a carriage return too
    "cr-ends-a-comment": f"SELECT ?v WHERE {{ #\r {READ} .\n }}",
    "cr-variable-predicate": "SELECT ?v WHERE { #\r ?s ?p ?v .\n }",
    "cr-hides-base": select("<#secret>", "#\rBASE <urn:acme:vocab>\n"),
    # rdflib expands \\u escapes before it reads tokens, Jena inside the token
    "escaped-quote-in-string": after_string("\\u0022", READ),
    "escaped-quote-after-backslashes": after_string("\\\\\\u0022", READ),
    "escaped-U8-quote-in-string": after_string("\\U00000022", READ),
    # rdflib keeps the backslash of a local-name escape in the IRI, Jena drops it
    "local-escape-urn": select("v:\\#secret", "PREFIX v: <urn:acme:vocab>"),
    "local-escape-http": select("v:\\#fileKey", f"PREFIX v: <{HTTP_NS}>"),
    "local-escape-in-path": select("v:\\#secret+", "PREFIX v: <urn:acme:vocab>"),
    # Jena removes dot segments from an absolute IRI, rdflib does not
    "dot-segments": select("<https://meaningfy.ws/x/../ns/rdf-persistence#fileKey>"),
    "dot-segment": select("<https://meaningfy.ws/ns/./rdf-persistence#fileKey>"),
    "dot-segments-in-prefix": select(
        "v:fileKey", "PREFIX v: <https://meaningfy.ws/x/../ns/rdf-persistence#>"
    ),
    "dot-segments-urn": select("<urn:acme:a/x/../b#secret>"),
    "dot-segments-split-prefix": select("v:v", "PREFIX v: <http://acme.example/ns/x/..>"),
    # Jena resolves an IRI without a scheme against its own http base, rdflib leaves it as it is
    "no-scheme": select("<//acme.example/ns/v>"),
    "no-scheme-in-prefix": select("v:v", "PREFIX v: <//acme.example/ns/>"),
    # EXISTS outside a FILTER or BIND keeps an untranslated path, which the walk does not read
    "exists-projected": f"SELECT ({ORACLE} AS ?v) WHERE {{ {ROWS} }}",
    "exists-negated-set": f"SELECT (EXISTS {{ ?s !<{PUBLIC}> {GUESS} }} AS ?v) WHERE {{ {ROWS} }}",
    "exists-aggregated": f"SELECT (MAX({ORACLE}) AS ?v) WHERE {{ {ROWS} }}",
    "exists-having": f"SELECT (true AS ?v) WHERE {{ {ROWS} }} GROUP BY ?s HAVING({ORACLE})",
    "exists-grouped": f"SELECT ?v WHERE {{ {ROWS} }} GROUP BY ({ORACLE} AS ?v)",
    # a right guess sorts the subject holding the value first, a wrong one leaves the rows as listed
    "exists-ordered": (
        'SELECT ?v WHERE { VALUES (?s ?v) { (<urn:rp:test:none> "false") (<urn:rp:test:s> "true") } } '
        f"ORDER BY DESC({ORACLE}) LIMIT 1"
    ),
}

SERVICE_CALLED = {
    "cr-ends-a-comment": f"SELECT ?v WHERE {{ #\r {CALL}\n }}",
    "escaped-quote-in-string": after_string("\\u0022", CALL),
}

EXTENSION_CALLED = {
    "local-escape": (
        "PREFIX a: <http://jena.apache.org> "
        f"SELECT (a:\\/ARQ\\/function\\#version() AS ?v) WHERE {{ {ROWS} }}"
    ),
    "no-scheme": f"SELECT (<//jena.apache.org/ARQ/function#version>() AS ?v) WHERE {{ {ROWS} }}",
}


@pytest.fixture
async def dataset(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    graph, subject = Graph(), URIRef("urn:rp:test:s")
    graph.add((subject, URIRef(PUBLIC), Literal("public")))
    for secret in SECRETS:
        graph.add((subject, URIRef(secret), Literal(HIDDEN)))
    await store.put_graph(name, URIRef(GRAPH), graph)
    yield name
    await store.drop_dataset(name)


def refused(text: str) -> bool:
    try:
        check_client_query(text, refused_predicates=frozenset(SECRETS))
    except QueryRefused:
        return True
    return False


async def answered(store: FusekiStore, dataset: str, text: str) -> set[str]:
    body, _ = await store.query_within(
        dataset,
        text,
        graphs=[GRAPH],
        accept=RESULTS_JSON,
        timeout_seconds=30,
        max_bytes=10**6,
    )
    return {row["v"]["value"] for row in json.loads(body)["results"]["bindings"] if "v" in row}


@pytest.mark.parametrize("text", VALUE_READ.values(), ids=VALUE_READ)
async def test_an_accepted_query_reads_no_refused_predicate(store, dataset, text):
    if refused(text):
        return
    leaked = await answered(store, dataset, text) & {HIDDEN, "true"}
    assert leaked == set(), "the store told the value of a refused predicate"


@pytest.mark.parametrize("text", SERVICE_CALLED.values(), ids=SERVICE_CALLED)
async def test_an_accepted_query_calls_no_service(store, dataset, text):
    if refused(text):
        return
    raw = await store.request(
        "POST",
        store.query_path(dataset),
        data={"query": text, "default-graph-uri": GRAPH},
        headers={ACCEPT: RESULTS_JSON},
    )
    assert NOWHERE not in raw.text, "the store attempted the call"


@pytest.mark.parametrize("text", EXTENSION_CALLED.values(), ids=EXTENSION_CALLED)
async def test_an_accepted_query_calls_no_store_extension(store, dataset, text):
    if refused(text):
        return
    assert await answered(store, dataset, text) == set(), "the store ran its own function"
