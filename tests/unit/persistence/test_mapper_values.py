"""The value path of the mapper: a class with no identifier written at, and read from, a named root."""

import pytest
from pydantic import ValidationError
from rdflib import RDF, BNode, Graph, URIRef

from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.domain.generated.values.loan_checks import (
    LoanCheck,
    LoanFinding,
    LoanStatus,
)
from tests.toy import toy_mapper, value_mapper

LIB = "https://example.org/ns/library#"
ROOT = URIRef("https://example.org/checks/1")
OTHER = URIRef("https://example.org/checks/2")


def _check(*codes: str, status: LoanStatus = LoanStatus.OVERDUE) -> LoanCheck:
    return LoanCheck(
        check_status=status, check_findings=[LoanFinding(finding_code=c) for c in codes]
    )


def test_a_value_is_written_at_its_root_and_read_back() -> None:
    check = _check("a", "b")
    graph = value_mapper().value_to_graph(check, ROOT)
    findings = list(graph.objects(ROOT, URIRef(LIB + "checkFindings")))
    assert (ROOT, RDF.type, URIRef(LIB + "LoanCheck")) in graph, (
        "the root is typed with the class IRI"
    )
    assert (ROOT, URIRef(LIB + "checkStatus"), URIRef(LIB + "LoanStatusOverdue")) in graph, (
        "the status is its meaning IRI"
    )
    assert len(findings) == 2, "one node per finding"
    assert all(isinstance(f, BNode) for f in findings), "each finding is a blank node"
    assert value_mapper().value_from_graph(LoanCheck, graph, ROOT) == check, "it reads back equal"


def test_two_values_in_one_graph_are_read_one_root_at_a_time() -> None:
    first, second = _check("a"), _check("b", status=LoanStatus.OK)
    graph = value_mapper().value_to_graph(first, ROOT) + value_mapper().value_to_graph(
        second, OTHER
    )
    assert value_mapper().value_from_graph(LoanCheck, graph, ROOT) == first, "the first is its own"
    assert value_mapper().value_from_graph(LoanCheck, graph, OTHER) == second, (
        "the second is its own"
    )


@pytest.mark.parametrize("findings", [[], None], ids=["empty", "none"])
def test_an_absent_list_reads_back_empty(findings: list[LoanFinding] | None) -> None:
    check = LoanCheck(check_status=LoanStatus.OK, check_findings=findings)
    graph = value_mapper().value_to_graph(check, ROOT)
    read = value_mapper().value_from_graph(LoanCheck, graph, ROOT)
    assert read.check_findings == [], "an empty list, whichever way it was given"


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


@pytest.mark.parametrize(
    "root", [None, BNode(), "https://example.org/checks/1"], ids=["none", "bnode", "str"]
)
def test_a_root_that_is_not_an_iri_is_refused(root: object) -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    with pytest.raises(TypeError, match="root must be an IRI"):
        value_mapper().value_to_graph(_check("a"), root)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="root must be an IRI"):
        value_mapper().value_from_graph(LoanCheck, graph, root)  # type: ignore[arg-type]


def test_a_root_absent_from_the_graph_is_refused() -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    with pytest.raises(ValueError, match="no statements about"):
        value_mapper().value_from_graph(LoanCheck, graph, OTHER)


def test_a_class_the_mapper_cannot_hold_as_a_value_is_refused() -> None:
    book = Book(id="https://example.org/books/1", label="Dune")
    with pytest.raises(ValueError, match="has an identifier"):
        toy_mapper().value_to_graph(book, ROOT)
    with pytest.raises(ValueError, match="has an identifier"):
        toy_mapper().value_from_graph(Book, Graph(), ROOT)
    with pytest.raises(ValueError, match="not a class of the schema"):
        toy_mapper().value_to_graph(_check("a"), ROOT)
    with pytest.raises(ValueError, match="not a class of the schema"):
        toy_mapper().value_from_graph(LoanCheck, Graph(), ROOT)


def test_a_graph_missing_a_required_slot_fails_validation() -> None:
    graph = value_mapper().value_to_graph(_check("a"), ROOT)
    graph.remove((None, URIRef(LIB + "findingCode"), None))
    with pytest.raises(ValidationError):
        value_mapper().value_from_graph(LoanCheck, graph, ROOT)
