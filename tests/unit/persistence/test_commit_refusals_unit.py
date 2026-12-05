"""The refusals of a commit: why a failed confirmation is refused (split-the-session D-1)."""

from datetime import UTC, datetime

import pytest
from rdflib import Graph, Literal

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.commit_refusals import CommitRefusals
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.persistence.services.stored_triples import new_marker
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from tests.toy import TENANT, book_iri

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)

NOW = datetime(2026, 11, 28, tzinfo=UTC)
BOOK = book_iri(1)


async def test_an_add_whose_graph_now_holds_another_version_is_a_conflict():  # TC-4.2d
    store = FakeStore()
    await store.create_dataset("db")
    scope = SessionScope.of(
        store,
        database="db",
        tenant_iri=TENANT,
        principal=Principal(id="https://example.org/people/ada"),
        clock=lambda: NOW,
        iris=DEFAULT_IRIS,
        may_read=None,
        catalogue=None,
    )
    rules = CommitRules(
        keys=(),
        guards=None,
        dependent_records=(),
        refused_types=frozenset(),
        allowed_types=None,
        record_activities=True,
        on_commit=None,
        removals=None,
        dependence=(),
        max_roots=10,
    )
    ledger = Ledger(scope, rules, served=None, refusing=frozenset(), marker=new_marker(NOW))
    graph = ledger.claim(BOOK)
    ledger.collect(
        BOOK, graph, None, "v1", (term(graph), "INSERT DATA {}"), term(graph), (None, None)
    )
    held = Graph(identifier=graph)
    held.add((graph, v.VERSION, Literal("v2")))
    await store.put_graph("db", graph, held)
    cascade = Cascade(
        (), 10, scope.registry, None, graph_of=scope.graph, query=scope.rows, asked=scope.asked
    )
    refusals = CommitRefusals(
        scope, rules, ledger, cascade, AggregateReads(scope, rules, None), None
    )

    with pytest.raises(Conflict) as raised:
        await refusals.diagnose()

    assert raised.value.iris == (BOOK,), f"the conflict names {raised.value.iris}"
    assert f"{BOOK} already exists" in str(raised.value), f"the message is {raised.value}"
