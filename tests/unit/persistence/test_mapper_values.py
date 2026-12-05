"""The value path of the mapper: a class with no identifier written at, and read from, a named root."""

import re
from collections.abc import Callable
from types import ModuleType

import pytest
from pydantic import ValidationError
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.persistence.services.mapper import Mapper, generated_models
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.domain.generated.values import loan_checks
from tests.fixtures.library.domain.generated.values.loan_checks import (
    LoanCheck,
    LoanFinding,
    LoanStatus,
)
from tests.toy import VALUE_SCHEMA, toy_mapper, value_mapper

pytestmark = pytest.mark.spec("rp-aggregate-store", "A value maps to and from a graph")

LIB = "https://example.org/ns/library#"
ROOT = URIRef("https://example.org/checks/1")
OTHER = URIRef("https://example.org/checks/2")
BOOK = "https://example.org/books/1"


def _check(*codes: str, status: LoanStatus = LoanStatus.OVERDUE) -> LoanCheck:
    return LoanCheck(
        check_status=status, check_findings=[LoanFinding(finding_code=c) for c in codes]
    )


@pytest.mark.spec(
    "rp-aggregate-store",
    "A value maps to and from a graph",
    "a value round-trips at its named root",
)
def test_a_value_is_written_at_its_root_and_read_back() -> None:
    check = _check("a", "b")
    graph = value_mapper().value_to_graph(check, ROOT)
    expected = Graph()
    expected.add((ROOT, RDF.type, URIRef(LIB + "LoanCheck")))
    expected.add((ROOT, URIRef(LIB + "checkStatus"), URIRef(LIB + "LoanStatusOverdue")))
    for code in ("a", "b"):
        finding = BNode()
        expected.add((ROOT, URIRef(LIB + "checkFindings"), finding))
        expected.add((finding, RDF.type, URIRef(LIB + "LoanFinding")))
        expected.add((finding, URIRef(LIB + "findingCode"), Literal(code)))
    assert isomorphic(graph, expected), (
        "the root is typed, the status is its meaning IRI, each finding is a typed blank node "
        "with its code"
    )
    assert value_mapper().value_from_graph(LoanCheck, graph, ROOT) == check, "it reads back equal"


@pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "two values in one graph"
)
def test_two_values_in_one_graph_are_read_one_root_at_a_time() -> None:
    first, second = _check("a"), _check("b", status=LoanStatus.OK)
    graph = value_mapper().value_to_graph(first, ROOT) + value_mapper().value_to_graph(
        second, OTHER
    )
    assert value_mapper().value_from_graph(LoanCheck, graph, ROOT) == first, "the first is its own"
    assert value_mapper().value_from_graph(LoanCheck, graph, OTHER) == second, (
        "the second is its own"
    )


@pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "an empty list comes back empty"
)
@pytest.mark.parametrize("findings", [[], None], ids=["empty", "none"])
def test_an_absent_list_reads_back_empty(findings: list[LoanFinding] | None) -> None:
    check = LoanCheck(check_status=LoanStatus.OK, check_findings=findings)
    graph = value_mapper().value_to_graph(check, ROOT)
    read = value_mapper().value_from_graph(LoanCheck, graph, ROOT)
    assert read.check_findings == [], "an empty list, whichever way it was given"


@pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "a list comes back in one order"
)
def test_nested_values_come_back_in_a_fixed_order_and_duplicates_stay() -> None:
    ordered = [_check("b", "a"), _check("a", "b")]
    reads = [
        value_mapper().value_from_graph(LoanCheck, value_mapper().value_to_graph(c, ROOT), ROOT)
        for c in ordered
    ]
    assert [f.finding_code for f in reads[0].check_findings or []] == ["a", "b"], "sorted"
    assert reads[0] == reads[1], "the same whatever the order given"
    twice = value_mapper().value_from_graph(
        LoanCheck, value_mapper().value_to_graph(_check("a", "a"), ROOT), ROOT
    )
    assert len(twice.check_findings or []) == 2, "two equal nested values are two blank nodes"


@pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "a root that is not an IRI"
)
@pytest.mark.parametrize(
    "root", [None, BNode(), "https://example.org/checks/1"], ids=["none", "bnode", "str"]
)
def test_a_root_that_is_not_an_iri_is_refused(root: object) -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    with pytest.raises(TypeError, match="root must be an IRI"):
        value_mapper().value_to_graph(_check("a"), root)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="root must be an IRI"):
        value_mapper().value_from_graph(LoanCheck, graph, root)  # type: ignore[arg-type]


@pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "a root the graph does not hold"
)
def test_a_root_absent_from_the_graph_is_refused() -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    with pytest.raises(ValueError, match="no statements about " + re.escape(str(OTHER))):
        value_mapper().value_from_graph(LoanCheck, graph, OTHER)


@pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "a class with an identifier"
)
@pytest.mark.parametrize(
    ("call", "advice"),
    [
        (lambda m: m.value_to_graph(Book(id=BOOK, label="Dune"), ROOT), "write it with to_graph"),
        (lambda m: m.value_from_graph(Book, Graph(), ROOT), "read it with from_graph"),
    ],
    ids=["write", "read"],
)
def test_a_class_with_an_identifier_is_refused_naming_the_aggregate_call(
    call: Callable[[Mapper], object], advice: str
) -> None:
    with pytest.raises(ValueError, match="has an identifier: " + re.escape(advice)):
        call(toy_mapper())


@pytest.mark.parametrize(
    "call",
    [
        lambda m: m.value_to_graph(_check("a"), ROOT),
        lambda m: m.value_from_graph(LoanCheck, Graph(), ROOT),
    ],
    ids=["write", "read"],
)
def test_a_class_outside_the_schema_is_refused(call: Callable[[Mapper], object]) -> None:
    with pytest.raises(ValueError, match="LoanCheck is not a class of the schema"):
        call(toy_mapper())


def test_a_graph_missing_a_required_slot_fails_validation() -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    graph.remove((None, URIRef(LIB + "findingCode"), None))
    with pytest.raises(ValidationError):
        value_mapper().value_from_graph(LoanCheck, graph, ROOT)


def test_a_nested_class_missing_from_the_generated_models_is_a_lookup_error() -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    without_finding = ModuleType(loan_checks.__name__)
    without_finding.LoanCheck = LoanCheck  # type: ignore[attr-defined]
    mapper = Mapper(load_schema(VALUE_SCHEMA), generated_models(without_finding))
    with pytest.raises(LookupError, match="LoanFinding"):
        mapper.value_from_graph(LoanCheck, graph, ROOT)


@pytest.mark.spec(
    "rp-aggregate-store",
    "An aggregate's slots map to and from its graph",
    "equal values of a list come back as one",
)
def test_two_equal_literals_in_a_list_come_back_as_one_value() -> None:
    book = Book(id=BOOK, label="Dune", authors=["Ann", "Ann"])
    read = toy_mapper().from_graph(Book, BOOK, toy_mapper().to_graph(book), None)
    assert read.authors == ["Ann"], "a graph holds a statement once, so the literal list shrinks"
