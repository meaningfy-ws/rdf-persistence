"""Steps of ``value_class_mapping.feature`` (value-class-mapping 1.2, T10).

A loan check (a value class, no identifier) is written at a named root, serialised as Turtle, loaded as a
graph of a book, committed with it and read back by a new session over the same fake store.
"""

import asyncio
from dataclasses import dataclass, field

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rdflib import Graph, URIRef

from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.testkit import FakeStore, fake_session
from tests.fixtures.library.domain.generated.values.loan_checks import (
    LoanCheck,
    LoanFinding,
    LoanStatus,
)
from tests.toy import TENANT, book_iri, dune, toy_mapper, value_mapper

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "A value maps to and from a graph", "a value in a loaded graph"
)

scenarios("value_class_mapping.feature")

CHECK_ROOT = URIRef("https://example.org/checks/1")


@dataclass
class Run:
    """One scenario: the store, the book, the check loaded and the check read back."""

    store: FakeStore = field(default_factory=FakeStore)
    book: str = ""
    check: LoanCheck | None = None
    loaded: URIRef | None = None
    read: LoanCheck | None = None

    def session(self):
        return fake_session(self.store, tenant_iri=TENANT)


@pytest.fixture
def run() -> Run:
    return Run()


@given("Ada's library holds the book b1")
def _book(run):
    run.book = book_iri(1)


@given(
    parsers.parse(
        "a loan check at the IRI https://example.org/checks/1 with the status {status} "
        "and the findings {findings}"
    )
)
def _check(run, status, findings):
    codes = [] if findings == "none" else findings.split(", ")
    run.check = LoanCheck(
        check_status=LoanStatus(status),
        check_findings=[LoanFinding(finding_code=code) for code in codes],
    )


@when("the check is loaded as a graph of b1 and b1 is committed with it")
def _commit(run):
    async def go() -> None:
        graph = value_mapper().value_to_graph(run.check, CHECK_ROOT)
        async with run.session() as session:
            run.loaded = await session.load_graph(
                run.book, graph.serialize(format="turtle").encode(), rdf_format=RdfFormat.TURTLE
            )
            await session.add_graph(
                run.book, toy_mapper().to_triples(dune(run.book, chapters=1)), [run.loaded]
            )

    asyncio.run(go())


@when(
    "a new session reads that loaded graph and the check is read from it "
    "at https://example.org/checks/1"
)
def _read(run):
    async def go() -> Graph:
        async with run.session() as session:
            return await session.loaded_graph(run.book, str(run.loaded))

    run.read = value_mapper().value_from_graph(LoanCheck, asyncio.run(go()), CHECK_ROOT)


@then("the check read equals the check loaded")
def _equal(run):
    assert run.read == run.check, "the check read back is the check that was loaded"


@then(parsers.parse("its findings are {findings}"))
def _findings(run, findings):
    codes = [] if findings == "none" else findings.split(", ")
    assert [f.finding_code for f in run.read.check_findings or []] == codes, (
        "the findings read are the findings loaded, none being an empty list"
    )
