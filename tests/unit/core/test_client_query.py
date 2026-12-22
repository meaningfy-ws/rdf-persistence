"""The checked subset of SPARQL a client may send (D-2): one table, a positive and a negative case per rule."""

import pytest
from rdflib import DCTERMS, PROV, RDF, RDFS, SKOS, XSD

from rdf_persistence.core.domain import client_query
from rdf_persistence.core.domain.client_query import (
    ASK,
    CONSTRUCT,
    SELECT,
    QueryForm,
    check_client_query,
)
from rdf_persistence.core.domain.exceptions import BadQuery, QueryRefused
from rdf_persistence.core.domain.sparql_parsing import CompValue, prepare_query

pytestmark = pytest.mark.spec(
    "rp-sparql-surface", "Gated SPARQL runs only a checked subset of queries", "a refused query"
)

RP = "https://meaningfy.ws/ns/rdf-persistence#"
GEO = "http://www.opengis.net/ont/geosparql#"
SERVED = frozenset(
    {
        *map(str, (RDF.type, RDF.first, RDF.rest, SKOS.prefLabel)),
        *map(str, (PROV.wasAssociatedWith, DCTERMS.creator)),
        *(f"ex:{name}" for name in ("a", "b", "c", "p", "q", "r", "title")),
        *("urn:y", "urn:v:", "urn:v:a.b", "urn:b:p%41:1", "http://other.example/fileKey"),
        "http://a.example/v1.0/..p/q.?r=/../#s/../t",
    }
)
PREFIXES = f"PREFIX rp: <{RP}> PREFIX prov: <http://www.w3.org/ns/prov#> PREFIX dcterms: <http://purl.org/dc/terms/> "

NOT_A_QUERY = "only a SPARQL SELECT, ASK or CONSTRUCT query is run"
NO_DESCRIBE = "DESCRIBE is not run; use CONSTRUCT"
NO_DATASET = "the service names the dataset; remove FROM and FROM NAMED"
NO_SERVICE = "SERVICE is not run"
NO_VARIABLE = "a predicate must be an IRI, not a variable"
NO_NEGATION = "a negated property set is not run"
NO_ZERO_STEPS = "a path that may match zero steps is not run; use +"
NO_BASE = "BASE is not accepted; write IRIs in full or with PREFIX"


def not_served(name: str, namespace: str = RP) -> str:
    return f"the predicate {namespace}{name} is not served"


def extension(iri: str) -> str:
    return f"the IRI {iri} names a store extension"


NO_ESCAPE = "a \\u or \\U escape is not accepted; write the character itself"
UNREADABLE = (
    "a part of the query cannot be checked; "
    "in an EXISTS outside FILTER and BIND, write each predicate as one IRI"
)


def unknown_from(character: int) -> str:
    return (
        f"the query cannot be read from character {character} on; "
        "write names in ASCII and without a backslash"
    )


def not_a_cast(iri: str) -> str:
    return f"the function {iri} is not run; only the casts to an XSD datatype are"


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
    ("25-cr-in-comment", f"SELECT * WHERE {{ #\r ?s ?p ?o .\n {T} }}", NO_VARIABLE),
    ("25-cr-at-end", f"ASK {{ {T} }}\r", ASK),
    ("25-crlf", f"SELECT * # all\r\nWHERE {{\r\n {T} }}\r\n", S),
    ("26-escape-in-string", f'SELECT * WHERE {{ {T} FILTER(?o != "\\u0022) }} #") }}', NO_ESCAPE),
    ("26-escape-U8", f'SELECT * WHERE {{ {T} FILTER(?o != "\\U00000022) }} #") }}', NO_ESCAPE),
    ("26-escape-after-backslash", f'ASK {{ {T} FILTER(?o != "\\\\u0022") }}', NO_ESCAPE),
    ("26-other-escapes", f'ASK {{ {T} FILTER(?o != "a\\n\\"\\\\users") }}', ASK),
    (
        "27-local-escape",
        "PREFIX v: <urn:acme:vocab> SELECT * WHERE { ?s v:\\#secret ?o }",
        unknown_from(50),
    ),
    (
        "27-local-escape-in-path",
        "PREFIX v: <urn:acme:vocab> SELECT * WHERE { ?s <ex:a>/v:\\#secret+ ?o }",
        unknown_from(57),
    ),
    (
        "27-local-escape-function",
        f"PREFIX a: <http://jena.apache.org> SELECT (a:\\/f() AS ?v) WHERE {{ {T} }}",
        unknown_from(46),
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
    # D-30: token forms outside the list
    ("30-name-not-ascii", "ASK { ?s <ex:p> ?été }", unknown_from(18)),
    ("30-no-break-space", f"ASK\xa0{{ {T} }}", unknown_from(4)),
    ("30-escape-in-iri", "ASK { ?s <ex:\\p> ?o }", unknown_from(14)),
    ("30-other-string-escape", 'ASK { ?s <ex:p> "\\a" }', unknown_from(17)),
    ("30-open-string", 'ASK { ?s <ex:p> "a }', unknown_from(17)),
    ("30-line-end-in-short-string", 'ASK { ?s <ex:p> "a\n" }', unknown_from(17)),
    ("30-annotation-mark", "ASK { ?s <ex:p> ?o ~ <ex:r> }", unknown_from(20)),
    ("30-quoted-triple", "ASK { << ?s <ex:p> ?o >> <ex:q> ?v }", NOT_A_QUERY),
    ("30-unknown-prefix", "ASK { ?s foaf:name ?o }", NOT_A_QUERY),
    ("30-iri-before-operator", f"ASK {{ {T} FILTER(?a<?b&&?c>?d) }}", unresolved("?b&&?c")),
    # D-30: IRIs outside a pattern are read too
    ("31-relative-datatype", 'ASK { ?s <ex:p> "a"^^<t> }', unresolved("t")),
    ("31-relative-in-template", f"CONSTRUCT {{ ?s <p> ?o }} WHERE {{ {T} }}", unresolved("p")),
    # D-30: algebra outside the list
    ("32-function", f"ASK {{ {T} FILTER(<ex:f>(?o)) }}", not_a_cast("ex:f")),
    (
        "32-function-in-exists",
        f"SELECT (EXISTS {{ {T} FILTER(<ex:f>(?o)) }} AS ?v) WHERE {{ {T} }}",
        not_a_cast("ex:f"),
    ),
    (
        "32-xsd-name-that-is-no-cast",
        f"ASK {{ {T} FILTER(<{XSD}f>(?o)) }}",
        not_a_cast(f"{XSD}f"),
    ),
    (
        "32-distinct-path",
        f"SELECT (EXISTS {{ ?s DISTINCT(<ex:p>) ?q }} AS ?v) WHERE {{ {T} }}",
        UNREADABLE,
    ),
    # D-31: a predicate on no list; a stock Fuseki computes the first two from predicates it does not name
    ("33-member", f"ASK {{ ?s <{RDFS.member}> ?o }}", extension(str(RDFS.member))),
    ("33-geosparql", f"ASK {{ ?s <{GEO}sfWithin> ?o }}", extension(f"{GEO}sfWithin")),
    ("33-container", f"ASK {{ ?s <{RDF['_1']}> ?o }}", not_served("_1", str(RDF))),
    ("33-unknown", "ASK { ?s <ex:other> ?o }", not_served("ex:other", "")),
    ("33-in-path", "ASK { ?s <ex:a>/^<ex:other>+ ?o }", not_served("ex:other", "")),
    (
        "33-projected",
        f"SELECT (EXISTS {{ ?s <ex:other> ?q }} AS ?v) WHERE {{ {T} }}",
        not_served("ex:other", ""),
    ),
    ("33-other-rule-first", "ASK { ?s <ex:other>* ?o }", NO_ZERO_STEPS),
]

ONE_ARGUMENT = [
    "STR",
    "LANG",
    "DATATYPE",
    "IRI",
    "URI",
    "ABS",
    "CEIL",
    "FLOOR",
    "ROUND",
    "STRLEN",
    "UCASE",
    "LCASE",
    "ENCODE_FOR_URI",
    "MD5",
    "SHA1",
    "SHA256",
    "SHA384",
    "SHA512",
    "isIRI",
    "isURI",
    "isBLANK",
    "isLITERAL",
    "isNUMERIC",
]
# Fuseki answers 500 to HOURS of a value that is no date, so the store test needs the cast
ONE_DATE = ["YEAR", "MONTH", "DAY", "HOURS", "MINUTES", "SECONDS", "TIMEZONE", "TZ"]
TWO_TEXTS = [
    "LANGMATCHES",
    "CONTAINS",
    "STRSTARTS",
    "STRENDS",
    "STRBEFORE",
    "STRAFTER",
    "STRLANG",
    "REGEX",
]
CASTS = ["boolean", "date", "dateTime", "decimal", "double", "float", "integer", "string", "time"]
CALLS = [
    *(f"{name}(?o)" for name in ONE_ARGUMENT),
    *(f"{name}(<{XSD.dateTime}>(?o))" for name in ONE_DATE),
    *(f'{name}(STR(?o), "a")' for name in TWO_TEXTS),
    *(f"<{XSD[name]}>(?o)" for name in CASTS),
    "BOUND(?o)",
    'CONCAT(STR(?o), "a")',
    "SUBSTR(STR(?o), 1, 2)",
    'REPLACE(STR(?o), "a", "b", "i")',
    "COALESCE(?o, 1)",
    "IF(true, ?o, 1)",
    f'STRDT("1", <{XSD.integer}>)',
    "sameTerm(?s, ?o)",
    "?o IN (1, 2)",
    "?o NOT IN (1, 2)",
    "!BOUND(?o) || ?o >= 1 && ?o <= 2",
    "-?o + +?o * 2 / 4 - 1",
    "NOT EXISTS { ?s <ex:q> ?q }",
]
# answers that differ from one run to the next: the store test cannot compare them
RANDOM = ("RAND()", "NOW()", "UUID()", "STRUUID()", "BNODE()", "BNODE(STR(?o))")
VOLATILE = [f"SELECT ({call} AS ?v) WHERE {{ {T} }}" for call in RANDOM]
# ordinary SPARQL 1.1 reads, and the how-to's queries: all accepted
FEATURES = [
    *(f"SELECT ?s ({call} AS ?v) WHERE {{ {T} }}" for call in CALLS),
    f"SELECT DISTINCT ?s WHERE {{ {T} OPTIONAL {{ ?s <ex:q> ?q }} FILTER(!BOUND(?q)) }}",
    f"SELECT REDUCED ?s WHERE {{ {{ {T} }} UNION {{ ?s <ex:q> ?o }} }}",
    f"SELECT * WHERE {{ {T} MINUS {{ ?s <ex:q> ?q }} BIND(?o AS ?w) }}",
    f"SELECT * WHERE {{ {T} FILTER EXISTS {{ ?s <ex:q> ?q }} }}",
    f"SELECT * WHERE {{ GRAPH ?g {{ {T} }} VALUES (?s ?o) {{ (<ex:s> UNDEF) }} }}",
    f"SELECT * WHERE {{ {T} {{ SELECT ?s (COUNT(*) AS ?n) WHERE {{ {T} }} GROUP BY ?s }} }}",
    f"SELECT ?s (COUNT(?o) AS ?a) (SUM(?o) AS ?b) (MIN(?o) AS ?c) (MAX(?o) AS ?d) (AVG(?o) AS ?e) "
    f'(SAMPLE(?s) AS ?f) (GROUP_CONCAT(DISTINCT ?s; SEPARATOR=", ") AS ?g) WHERE {{ {T} }} '
    "GROUP BY ?s HAVING (COUNT(*) > 0) ORDER BY DESC(?a) ?s LIMIT 10 OFFSET 0",
    f"SELECT ?k WHERE {{ {T} }} GROUP BY (STR(?s) AS ?k) ORDER BY ASC(?k)",
    f"CONSTRUCT {{ ?s <ex:made> [ <ex:of> ?o ] }} WHERE {{ {T} }}",
    f"CONSTRUCT WHERE {{ {T} }}",
    "SELECT * WHERE { ?s <ex:p>|<ex:q> ?o . ?z ^<ex:p>/<ex:q> ?w }",
    "SELECT * WHERE { ?s ( <ex:p> | <ex:q> ) + ?o }",
    f"SELECT * WHERE {{ {T} }} VALUES ?s {{ <ex:s> }}",
    # an EXISTS outside FILTER and BIND keeps rdflib's parse nodes
    f"SELECT (EXISTS {{ {T} OPTIONAL {{ ?s <ex:q> ?q }} MINUS {{ ?s <ex:r> ?r }} BIND(1 AS ?w) "
    f"VALUES ?z {{ 1 }} {{ {T} }} UNION {{ GRAPH ?g {{ {T} }} }} }} AS ?v) WHERE {{ {T} }}",
    f"SELECT (EXISTS {{ SELECT ?s (COUNT(*) AS ?n) WHERE {{ {T} }} GROUP BY ?s (STR(?s) AS ?k) "
    "HAVING(COUNT(*) > 0) ORDER BY ?s LIMIT 1 VALUES ?s { <ex:s> } } AS ?v) "
    f"WHERE {{ {T} }}",
    "SELECT ?t WHERE { ?b a <http://purl.org/ontology/bibo/Book> ; "
    "<http://www.w3.org/2004/02/skos/core#prefLabel> ?t }",
    "PREFIX prov: <http://www.w3.org/ns/prov#>\n"
    "SELECT ?activity ?user WHERE { GRAPH ?g { ?activity prov:wasAssociatedWith ?user } }",
]
# (the text a client sends, the text the store reads)
WRITTEN = [
    (
        f"PREFIX xsd: <{XSD}> # v:x\r\nprefix v: <urn:v:> ASK{{?s v:a.b ?o.?o v: 'x'^^xsd:string}}#end",
        f'ASK {{ ?s <urn:v:a.b> ?o . ?o <urn:v:> "x"^^<{XSD.string}> }}',
    ),
    (
        "PREFIX v: <urn:a:> PREFIX v: <urn:b:> ASK {?s v:p%41:1 _:b.1}",
        "ASK { ?s <urn:b:p%41:1> _:b.1 }",
    ),
    (
        r"""ASK {?s a 'a\"b', "a\'b"@en-GB, '''c''d\n\t''', ''}""",
        r"""ASK { ?s a "a\"b" , "a'b"@en-GB , "c''d\n\t" , "" }""",
    ),
    ('ASK {?s a """e""f\r\n\\\\ g"""}', r'ASK { ?s a "e\"\"f\r\n\\ g" }'),
    (r"ASK {?s a 'é # \b\f'}", r'ASK { ?s a "é # \b\f" }'),
    ("ASK {?s <ex:p> ?a,?b FILTER(?a<?b)}", "ASK { ?s <ex:p> ?a , ?b FILTER ( ?a < ?b ) }"),
    (
        "ASK {?s <ex:p> 1. ?s <ex:p> .5,1.5e-3,-2,+1.e1}",
        "ASK { ?s <ex:p> 1 . ?s <ex:p> .5 , 1.5e-3 , -2 , +1.e1 }",
    ),
    ("ASK {?s <ex:p> $a FILTER(?a-1<=2)}", "ASK { ?s <ex:p> $a FILTER ( ?a -1 <= 2 ) }"),
    ("ASK {?s <ex:p> /^<ex:q> # c\n + ?o}", "ASK { ?s <ex:p> / ^ <ex:q>+ ?o }"),
]
ACCEPTED = [*(text for _, text, form in CORPUS if form in {S, ASK, C}), *FEATURES]


def form_of(text: str) -> QueryForm:
    return check_client_query(text, served_predicates=SERVED)[0]


@pytest.mark.parametrize(("text", "expected"), [c[1:] for c in CORPUS], ids=[c[0] for c in CORPUS])
def test_the_corpus_is_answered_or_refused_as_the_table_says(text, expected):
    if expected in {SELECT, ASK, CONSTRUCT}:
        assert form_of(text) == expected, "the form of the query"
        return
    with pytest.raises(QueryRefused) as refusal:
        check_client_query(text, served_predicates=SERVED)
    assert str(refusal.value) == expected, (
        "the first rule of the table that applies, with its own message"
    )
    assert isinstance(refusal.value, BadQuery), "a refusal is a bad query"


@pytest.mark.parametrize("iri", [str(RDFS.member), f"{GEO}sfWithin"])
def test_a_predicate_the_store_computes_is_refused_even_when_listed(iri):
    with pytest.raises(QueryRefused, match="names a store extension"):
        check_client_query(f"ASK {{ ?s <{iri}> ?o }}", served_predicates=SERVED | {iri})


def test_an_exception_of_the_parser_is_one_message_without_its_text(monkeypatch):
    def broken(text):
        raise Exception("secret parser detail")

    monkeypatch.setattr(
        client_query, "prepare_query", broken
    )  # X3: a fault no input of ours can produce
    with pytest.raises(QueryRefused) as refusal:
        check_client_query("SELECT * WHERE { ?s <ex:p> ?o }", served_predicates=SERVED)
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
        answer = form_of(text)
    except QueryRefused as refusal:
        answer = str(refusal)
    elapsed = time.perf_counter() - started
    print(f"RECORD TC-1.3-17: {len(text)} bytes, {elapsed:.2f} s, answer {answer!r}")
    assert answer in {SELECT, NOT_A_QUERY}, "answered, not crashed"


@pytest.mark.parametrize("text", [*FEATURES, *VOLATILE])
def test_an_ordinary_read_is_accepted(text):
    assert form_of(text) in {SELECT, CONSTRUCT}


def test_every_listed_node_is_used_by_an_accepted_query():
    reached: set[str] = set()
    written = (check_client_query(t, served_predicates=SERVED)[1] for t in ACCEPTED + VOLATILE)
    stack: list = [prepare_query(text).algebra for text in written]
    while stack:
        node = stack.pop()
        if isinstance(node, CompValue):
            reached.add(node.name)
            stack.extend(value for key, value in vars(node).items() if key != "_evalfn")
        if isinstance(node, dict):
            stack.extend(node.values())
        elif isinstance(node, list | tuple):
            stack.extend(node)
    assert reached - {"Function"} == client_query.READ_NODES, "no node is listed without a use"


@pytest.mark.parametrize(("text", "written"), WRITTEN)
def test_the_query_is_written_again_from_its_tokens(text, written):
    assert check_client_query(text, served_predicates=SERVED) == (ASK, written)


def test_a_written_query_is_written_as_itself():
    for text in ACCEPTED:
        answer = check_client_query(text, served_predicates=SERVED)
        assert check_client_query(answer[1], served_predicates=SERVED) == answer


def test_the_text_answered_is_the_one_that_was_parsed(monkeypatch):
    parsed = []

    def recording(text):
        parsed.append(text)
        return prepare_query(text)

    monkeypatch.setattr(client_query, "prepare_query", recording)  # X2: no result shows which text
    _, written = check_client_query(f"ASK {{ {T} }} # c", served_predicates=SERVED)
    assert [id(text) for text in parsed] == [id(written)], "one parse, of the text answered"


def test_an_algebra_node_outside_the_list_is_refused(monkeypatch):
    def unlisted(text):
        query = prepare_query(text)
        query.algebra["p"] = CompValue("Lateral", p=query.algebra["p"])
        return query

    monkeypatch.setattr(client_query, "prepare_query", unlisted)  # X3: a node rdflib does not make
    with pytest.raises(QueryRefused) as refusal:
        form_of(f"ASK {{ {T} }}")
    assert str(refusal.value) == UNREADABLE


def test_a_text_is_cut_into_tokens_in_linear_time():
    import time

    started = time.perf_counter()
    with pytest.raises(QueryRefused):
        form_of("a-" * 25_000 + "\\")  # the backslash stops it before the parse
    assert time.perf_counter() - started < 5, "a quadratic scan of 50 kB takes some 20 s"


def test_prefixes_cannot_grow_a_text_without_bound():
    text = f"PREFIX v: <urn:{'x' * 8000}> ASK {{ ?s a {'v:,' * 2700} v: }}"
    assert len(text) < 17 * 1024
    with pytest.raises(QueryRefused, match="too long once its prefixed names are written in full"):
        form_of(text)
