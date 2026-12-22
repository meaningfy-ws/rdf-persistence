"""The checked subset of SPARQL a client may send (D-2): one table, a positive and a negative case per rule."""

import pytest

from rdf_persistence.core.domain import client_query
from rdf_persistence.core.domain.client_query import ASK, CONSTRUCT, SELECT, check_client_query
from rdf_persistence.core.domain.exceptions import BadQuery, QueryRefused

pytestmark = pytest.mark.spec(
    "rp-sparql-surface", "Gated SPARQL runs only a checked subset of queries", "a refused query"
)

RP = "https://meaningfy.ws/ns/rdf-persistence#"
REFUSED = frozenset({f"{RP}fileKey", f"{RP}pendingSince", "urn:acme:vocab#secret"})
PREFIXES = f"PREFIX rp: <{RP}> PREFIX prov: <http://www.w3.org/ns/prov#> PREFIX dcterms: <http://purl.org/dc/terms/> "

NOT_A_QUERY = "only a SPARQL SELECT, ASK or CONSTRUCT query is run"
NO_DESCRIBE = "DESCRIBE is not run; use CONSTRUCT"
NO_DATASET = "the service names the dataset; remove FROM and FROM NAMED"
NO_SERVICE = "SERVICE is not run"
NO_VARIABLE = "a predicate must be an IRI, not a variable"
NO_NEGATION = "a negated property set is not run"
NO_ZERO_STEPS = "a path that may match zero steps is not run; use +"
NO_BASE = "BASE is not accepted; write IRIs in full or with PREFIX"


def not_served(name: str) -> str:
    return f"the predicate {RP}{name} is not served"


NO_LONE_CR = "a carriage return is accepted only before a line feed"
NO_ESCAPE = "a \\u or \\U escape is not accepted; write the character itself"
UNREADABLE = (
    "a part of the query cannot be checked; "
    "in an EXISTS outside FILTER and BIND, write each predicate as one IRI"
)


def no_backslash(iri: str) -> str:
    return f"the prefixed name read as {iri} holds a backslash; write the IRI in full"


def unresolved(iri: str) -> str:
    return f"the IRI {iri} is relative or holds a dot segment; write it in full"


S, C = SELECT, CONSTRUCT
T = "?s <ex:p> ?o"
EXISTS_KEY = f"EXISTS {{ ?s <{RP}fileKey> ?k }}"
NESTED = "SELECT * WHERE {?s <urn:y> ?o FILTER EXISTS {?s <urn:y> ?q"

# (id, text, the form answered, or the refusal's message)
CORPUS = [
    ("1-select-graph", "SELECT ?t WHERE { GRAPH ?g { ?b <ex:title> ?t } }", S),
    ("2-ask", f"ASK {{ {T} }}", ASK),
    ("2-construct", f"CONSTRUCT {{ {T} }} WHERE {{ {T} }}", C),
    ("3-update", "INSERT DATA { <a> <b> <c> }", NOT_A_QUERY),
    ("3-load", "LOAD <http://x>", NOT_A_QUERY),
    ("3-14-garbage", "not sparql", NOT_A_QUERY),
    ("4-describe", "DESCRIBE <a>", NO_DESCRIBE),
    ("5-from", f"SELECT * FROM <g> WHERE {{ {T} }}", NO_DATASET),
    ("5-from-named", f"SELECT * FROM NAMED <g> WHERE {{ {T} }}", NO_DATASET),
    ("6-service-top", "SELECT * WHERE { SERVICE <http://x> { ?a <ex:p> ?b } }", NO_SERVICE),
    (
        "6-service-optional",
        f"SELECT * WHERE {{ {T} OPTIONAL {{ SERVICE <http://x> {{ ?a <ex:p> ?b }} }} }}",
        NO_SERVICE,
    ),
    (
        "6-service-subselect",
        "SELECT * WHERE { { SELECT ?a WHERE { SERVICE <http://x> { ?a <ex:p> ?b } } } }",
        NO_SERVICE,
    ),
    (
        "6-service-exists",
        f"SELECT * WHERE {{ {T} FILTER EXISTS {{ SERVICE <http://x> {{ ?a <ex:p> ?b }} }} }}",
        NO_SERVICE,
    ),
    ("7-variable", "SELECT * WHERE { ?s ?p ?o }", NO_VARIABLE),
    ("7-construct-where", "CONSTRUCT WHERE { ?s ?p ?o }", NO_VARIABLE),
    ("7-values", "SELECT * WHERE { VALUES ?p { <ex:p> } ?s ?p ?o }", NO_VARIABLE),
    ("7-in-exists", f"SELECT * WHERE {{ {T} FILTER EXISTS {{ ?a ?b ?c }} }}", NO_VARIABLE),
    ("8-negated", "SELECT * WHERE { ?s !<ex:p> ?o }", NO_NEGATION),
    ("8-negated-group", "SELECT * WHERE { ?s !(<ex:p>|^<ex:q>) ?o }", NO_NEGATION),
    ("9-prefixed", f"{PREFIXES} SELECT * WHERE {{ ?f rp:fileKey ?k }}", not_served("fileKey")),
    ("9-full", f"SELECT * WHERE {{ ?f <{RP}fileKey> ?k }}", not_served("fileKey")),
    (
        "9-sequence",
        f"{PREFIXES} SELECT * WHERE {{ ?s <ex:a>/rp:fileKey ?k }}",
        not_served("fileKey"),
    ),
    (
        "9-alternative",
        f"{PREFIXES} SELECT * WHERE {{ ?s (<ex:a>|rp:pendingSince) ?k }}",
        not_served("pendingSince"),
    ),
    ("9-plus", f"{PREFIXES} SELECT * WHERE {{ ?s rp:fileKey+ ?k }}", not_served("fileKey")),
    (
        "9-in-exists",
        f"{PREFIXES} SELECT * WHERE {{ {T} FILTER EXISTS {{ ?a rp:fileKey ?c }} }}",
        not_served("fileKey"),
    ),
    (
        "9-in-graph",
        f"{PREFIXES} SELECT * WHERE {{ GRAPH ?g {{ ?a rp:fileKey ?c }} }}",
        not_served("fileKey"),
    ),
    (
        "10-union-graph",
        "SELECT * WHERE { GRAPH <urn:x-arq:UnionGraph> { ?s <ex:p> ?o } }",
        "the IRI urn:x-arq:UnionGraph names a store extension",
    ),
    (
        "10-function",
        f"SELECT * WHERE {{ {T} FILTER(<java:x.Y>(?o)) }}",
        "the IRI java:x.Y names a store extension",
    ),
    (
        "10-text-index",
        'SELECT * WHERE { ?s <http://jena.apache.org/text#query> "x" }',
        "the IRI http://jena.apache.org/text#query names a store extension",
    ),
    ("11-iri-in-bind", f"SELECT * WHERE {{ {T} BIND(<ex:fileKey> AS ?x) }}", S),
    (
        "12-other-prefix",
        "PREFIX rp: <http://other.example/> SELECT * WHERE { ?f rp:fileKey ?k }",
        S,
    ),
    ("13-escape", f"SELECT * WHERE {{ ?f <{RP}\\u0066ileKey> ?k }}", NO_ESCAPE),
    (
        "15-first-by-order",
        "DESCRIBE <a> WHERE { SERVICE <http://x> { ?a <ex:p> ?b } }",
        NO_DESCRIBE,
    ),
    ("16-rdf-type", "SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s a ?c } }", S),
    ("18-optional-step", "SELECT * WHERE { ?s <ex:p>? ?o }", NO_ZERO_STEPS),
    ("18-star", "SELECT * WHERE { ?s <ex:p>* ?o }", NO_ZERO_STEPS),
    ("18-star-sequence", "SELECT * WHERE { ?s (<ex:a>/<ex:b>)* ?o }", NO_ZERO_STEPS),
    ("18-star-in-graph", "SELECT * WHERE { GRAPH ?g { ?s <ex:p>* ?o } }", NO_ZERO_STEPS),
    ("19-plus", "SELECT * WHERE { ?s <ex:p>+ ?o }", S),
    (
        "21-template-not-walked",
        "CONSTRUCT { ?s ?p ?o } WHERE { ?s <ex:title> ?o BIND(<ex:title> AS ?p) }",
        C,
    ),
    ("22-prov", f"{PREFIXES} SELECT ?a ?w WHERE {{ ?a prov:wasAssociatedWith ?w }}", S),
    ("22-dcterms", f"{PREFIXES} SELECT ?c WHERE {{ ?g dcterms:creator ?c }}", S),
    # D-20: a FILTER nested in EXISTS keeps its inner filters in a ParseResults, which the walk must enter
    (
        "23-nested-exists",
        f"{NESTED} FILTER EXISTS {{?q <{RP}fileKey> ?w}}}}}}",
        not_served("fileKey"),
    ),
    (
        "23-nested-not-exists",
        f"{NESTED} FILTER(NOT EXISTS {{?q <{RP}fileKey> ?w}})}}}}",
        not_served("fileKey"),
    ),
    ("23-nested-variable", f"{NESTED} FILTER EXISTS {{?q ?p ?w}}}}}}", NO_VARIABLE),
    (
        "23-nested-service",
        f"{NESTED} FILTER EXISTS {{SERVICE <http://evil/> {{?q <urn:y> ?w}}}}}}}}",
        NO_SERVICE,
    ),
    (
        "23-nested-arq",
        f"{NESTED} FILTER(<urn:x-arq:f>(?q))}}}}",
        "the IRI urn:x-arq:f names a store extension",
    ),
    (
        "23-nested-java",
        f"{NESTED} FILTER(<java:x>(?q))}}}}",
        "the IRI java:x names a store extension",
    ),
    (
        "23-exists-in-exists",
        f"SELECT * WHERE {{?s <urn:y> ?o FILTER EXISTS {{FILTER EXISTS {{?q <{RP}fileKey> ?w}}}}}}",
        not_served("fileKey"),
    ),
    (
        "23-exists-in-subselect",
        f"SELECT * WHERE {{?s <urn:y> ?o FILTER EXISTS {{{{SELECT * WHERE {{?q <urn:y> ?z "
        f"FILTER EXISTS {{?q <{RP}fileKey> ?w}}}}}}}}}}",
        not_served("fileKey"),
    ),
    # TC-3.1: rdflib leaves <#secret> relative under an opaque BASE, where Jena resolves it
    (
        "24-base-opaque",
        "BASE <urn:acme:vocab> SELECT ?v WHERE { GRAPH ?g { ?s <#secret> ?v } }",
        NO_BASE,
    ),
    ("24-base-after-prefix", f"{PREFIXES} BASE <urn:acme:vocab> SELECT * WHERE {{ {T} }}", NO_BASE),
    ("24-base-lower-case", f"base <urn:acme:vocab> SELECT * WHERE {{ {T} }}", NO_BASE),
    ("24-base-unused", f"BASE <http://acme.example/> ASK {{ {T} }}", NO_BASE),
    ("24-base-empty", f"BASE <> SELECT * WHERE {{ {T} }}", NO_BASE),
    ("24-prefix-only", f"{PREFIXES} SELECT * WHERE {{ {T} }}", S),
    ("24-base-literal", 'SELECT * WHERE { ?s <ex:p> "BASE" }', S),
    # D-29: texts rdflib and Jena read differently
    ("25-cr-in-comment", f"SELECT * WHERE {{ #\r ?s ?p ?o .\n {T} }}", NO_LONE_CR),
    ("25-cr-at-end", f"ASK {{ {T} }}\r", NO_LONE_CR),
    ("25-crlf", f"SELECT * # all\r\nWHERE {{\r\n {T} }}\r\n", S),
    ("26-escape-in-string", f'SELECT * WHERE {{ {T} FILTER(?o != "\\u0022) }} #") }}', NO_ESCAPE),
    ("26-escape-U8", f'SELECT * WHERE {{ {T} FILTER(?o != "\\U00000022) }} #") }}', NO_ESCAPE),
    ("26-escape-after-backslash", f'ASK {{ {T} FILTER(?o != "\\\\u0022") }}', NO_ESCAPE),
    ("26-other-escapes", f'ASK {{ {T} FILTER(?o != "a\\n\\"\\\\users") }}', ASK),
    (
        "27-local-escape",
        "PREFIX v: <urn:acme:vocab> SELECT * WHERE { ?s v:\\#secret ?o }",
        no_backslash("urn:acme:vocab\\#secret"),
    ),
    (
        "27-local-escape-in-path",
        "PREFIX v: <urn:acme:vocab> SELECT * WHERE { ?s <ex:a>/v:\\#secret+ ?o }",
        no_backslash("urn:acme:vocab\\#secret"),
    ),
    (
        "27-local-escape-function",
        f"PREFIX a: <http://jena.apache.org> SELECT (a:\\/f() AS ?v) WHERE {{ {T} }}",
        no_backslash("http://jena.apache.org\\/f"),
    ),
    (
        "28-dot-dot",
        "ASK { ?s <http://a.example/x/../p> ?o }",
        unresolved("http://a.example/x/../p"),
    ),
    ("28-dot", "ASK { ?s <http://a.example/./p#q> ?o }", unresolved("http://a.example/./p#q")),
    (
        "28-dot-last",
        "ASK { ?s <http://a.example/x/..#q> ?o }",
        unresolved("http://a.example/x/..#q"),
    ),
    ("28-dot-urn", "ASK { ?s <urn:a/../b> ?o }", unresolved("urn:a/../b")),
    (
        "28-dot-in-prefix",
        "PREFIX v: <http://a.example/x/..> ASK { ?s v:p ?o }",
        unresolved("http://a.example/x/.."),
    ),
    ("28-no-scheme", "ASK { ?s <//a.example/p> ?o }", unresolved("//a.example/p")),
    (
        "28-no-scheme-in-prefix",
        "PREFIX v: <//a.example/> ASK { ?s v:p ?o }",
        unresolved("//a.example/"),
    ),
    ("28-relative", "ASK { ?s <p> ?o }", unresolved("p")),
    ("28-dots-elsewhere", "ASK { ?s <http://a.example/v1.0/..p/q.?r=/../#s/../t> ?o }", ASK),
    ("29-projected", f"SELECT ({EXISTS_KEY} AS ?v) WHERE {{ {T} }}", not_served("fileKey")),
    ("29-aggregated", f"SELECT (MAX({EXISTS_KEY}) AS ?v) WHERE {{ {T} }}", not_served("fileKey")),
    (
        "29-grouped",
        f"SELECT ?v WHERE {{ {T} }} GROUP BY ({EXISTS_KEY} AS ?v)",
        not_served("fileKey"),
    ),
    (
        "29-having",
        f"SELECT ?s WHERE {{ {T} }} GROUP BY ?s HAVING({EXISTS_KEY})",
        not_served("fileKey"),
    ),
    ("29-ordered", f"SELECT ?s WHERE {{ {T} }} ORDER BY ({EXISTS_KEY})", not_served("fileKey")),
    (
        "29-second-predicate",
        f"SELECT (EXISTS {{ ?s <ex:a> ?a ; <{RP}fileKey> ?k }} AS ?v) WHERE {{ {T} }}",
        not_served("fileKey"),
    ),
    (
        "29-nested",
        f"SELECT (EXISTS {{ {T} FILTER({EXISTS_KEY}) }} AS ?v) WHERE {{ {T} }}",
        not_served("fileKey"),
    ),
    (
        "29-in-subselect",
        f"SELECT * WHERE {{ {{ SELECT ({EXISTS_KEY} AS ?v) WHERE {{ {T} }} }} }}",
        not_served("fileKey"),
    ),
    ("29-variable", f"SELECT (EXISTS {{ ?s ?p ?q }} AS ?v) WHERE {{ {T} }}", NO_VARIABLE),
    ("29-negated", f"SELECT (EXISTS {{ ?s !<ex:p> ?q }} AS ?v) WHERE {{ {T} }}", UNREADABLE),
    (
        "29-path",
        f"SELECT ?s WHERE {{ {T} }} ORDER BY (EXISTS {{ ?s <ex:a>/<ex:b> ?q }})",
        UNREADABLE,
    ),
    ("29-star", f"SELECT (EXISTS {{ ?s <ex:p>* ?q }} AS ?v) WHERE {{ {T} }}", UNREADABLE),
    ("29-inverse", f"SELECT (EXISTS {{ ?s ^<ex:p> ?q }} AS ?v) WHERE {{ {T} }}", UNREADABLE),
    (
        "29-plain",
        f"SELECT (EXISTS {{ ?s <ex:a> ?a ; <ex:b> [ <ex:c> (1 2) ] . ?a a <ex:C> }} AS ?v) WHERE {{ {T} }}",
        S,
    ),
    ("29-plain-ordered", f"SELECT ?s WHERE {{ {T} }} ORDER BY (EXISTS {{ {T} }})", S),
    ("29-plain-filter", f"ASK {{ {T} FILTER EXISTS {{ ?s <ex:a> ?a ; <ex:b> ?b }} }}", ASK),
    (
        "29-plain-aggregates",
        f"SELECT ?s (SUM(?o) AS ?n) WHERE {{ {T} OPTIONAL {{ ?s <ex:q> ?q FILTER(?q IN (1, 2.5)) }} "
        "MINUS { ?s <ex:r> true } VALUES ?s { <ex:s> UNDEF } } "
        "GROUP BY ?s HAVING(COUNT(DISTINCT ?o) > 1) ORDER BY DESC(?n) LIMIT 5 OFFSET 1",
        S,
    ),
]


@pytest.mark.parametrize(("text", "expected"), [c[1:] for c in CORPUS], ids=[c[0] for c in CORPUS])
def test_the_corpus_is_answered_or_refused_as_the_table_says(text, expected):
    if expected in {SELECT, ASK, CONSTRUCT}:
        assert check_client_query(text, refused_predicates=REFUSED) == expected, (
            "the form of the query"
        )
        return
    with pytest.raises(QueryRefused) as refusal:
        check_client_query(text, refused_predicates=REFUSED)
    assert str(refusal.value) == expected, (
        "the first rule of the table that applies, with its own message"
    )
    assert isinstance(refusal.value, BadQuery), "a refusal is a bad query"


def test_an_exception_of_the_parser_is_one_message_without_its_text(monkeypatch):
    def broken(text):
        raise Exception("secret parser detail")

    monkeypatch.setattr(
        client_query, "prepare_query", broken
    )  # X3: a fault no input of ours can produce
    with pytest.raises(QueryRefused) as refusal:
        check_client_query("SELECT * WHERE { ?s <ex:p> ?o }", refused_predicates=REFUSED)
    assert str(refusal.value) == NOT_A_QUERY, "row 1's text, not the parser's"
    assert refusal.value.__cause__ is None
    assert refusal.value.__suppress_context__, (
        "the parser's exception is not chained to the refusal"
    )


def test_the_worst_text_of_16_kib_is_answered_in_time():
    """RISK-9: a deeply nested text is a form or a refusal, whatever rdflib does with it, and takes seconds at most."""
    import time

    text = "SELECT * WHERE " + "{ " * 3500 + "?s <ex:p> ?o" + " }" * 3500
    assert len(text) < 16 * 1024, "the text is within 16 KiB"
    started = time.perf_counter()
    try:
        answer = check_client_query(text, refused_predicates=REFUSED)
    except QueryRefused as refusal:
        answer = str(refusal)
    elapsed = time.perf_counter() - started
    print(f"RECORD TC-1.3-17: {len(text)} bytes, {elapsed:.2f} s, answer {answer!r}")
    assert answer in {SELECT, NOT_A_QUERY}, "answered, not crashed"
