"""The session scope: what one session is built from, and the reads every part of it shares (split-the-session D-2)."""

import dataclasses
from datetime import UTC, datetime

import pytest
from rdflib import Graph, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import comment_activities, graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import TENANT
from tests.unit.persistence.dependent_helpers import A1

pytestmark = pytest.mark.spec("rp-aggregate-store", "A session reaches its store through one scope")

NOW = datetime(2026, 11, 28, tzinfo=UTC)
SELECT_ALL = "SELECT ?s WHERE { ?s ?p ?o }"


def scope_over(store: FakeStore) -> SessionScope:
    return SessionScope.of(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id="https://example.org/people/ada"),
        clock=lambda: NOW,
        iris=DEFAULT_IRIS,
        may_read=None,
        catalogue=None,
    )


class MixedRowsStore:
    """A store whose answer holds what is no result row, besides the row of a SELECT."""

    def __init__(self, row: ResultRow) -> None:
        self._row = row

    async def query(self, dataset: str, sparql: str) -> list:
        return ["not a row", self._row, 7]


@pytest.mark.parametrize(
    ("iri", "expected"),
    [
        (TENANT, DEFAULT_IRIS.meta(TENANT)),
        (A1, graph_iri(A1)),
    ],
    ids=["tenant root", "aggregate"],
)
def test_the_graph_of_an_iri(store: FakeStore, iri: str, expected: URIRef) -> None:
    assert scope_over(store).graph(iri) == expected, "the tenant root is in the meta graph"


def test_the_scope_names_the_comment_activity_graph(store: FakeStore) -> None:
    scope = scope_over(store)
    assert scope.comment_activities == comment_activities(scope.provenance), (
        "named from the provenance graph"
    )


def test_the_graph_of_a_foreign_iri_is_refused(store: FakeStore) -> None:
    with pytest.raises(InvalidIri) as refused:
        scope_over(store).graph("https://elsewhere/x")
    assert str(refused.value) == (
        f"'https://elsewhere/x' is not an aggregate IRI of the tenant {TENANT!r}"
    ), "the message names the IRI and the tenant"


async def test_rows_keeps_only_result_rows(store: FakeStore) -> None:
    graph = Graph()
    graph.add((URIRef(A1), URIRef(A1), URIRef(A1)))
    row = next(r for r in graph.query(SELECT_ALL) if isinstance(r, ResultRow))
    scope = dataclasses.replace(scope_over(store), store=MixedRowsStore(row))
    assert await scope.rows(SELECT_ALL) == [row], "a value that is no result row is dropped"


def test_the_scope_is_frozen(store: FakeStore) -> None:
    scope = scope_over(store)
    replaced = dataclasses.replace(scope, clock=lambda: datetime(2000, 1, 1, tzinfo=UTC))
    assert replaced.clock() != scope.clock(), "a copy with another clock works"
    with pytest.raises(dataclasses.FrozenInstanceError):
        scope.clock = lambda: NOW  # type: ignore[misc]
