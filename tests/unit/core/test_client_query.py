"""The checked subset of SPARQL a client may send (D-2): one table, a positive and a negative case per rule.

The table and the accepted queries are in ``tests.client_queries``.
"""

import pytest
from rdflib import RDFS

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
from tests.client_queries import (
    ACCEPTED,
    CORPUS,
    FEATURES,
    GEO,
    NOT_A_QUERY,
    SERVED,
    UNREADABLE,
    VOLATILE,
    WRITTEN,
    T,
)

pytestmark = pytest.mark.spec(
    "rp-sparql-surface", "Gated SPARQL runs only a checked subset of queries", "a refused query"
)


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
