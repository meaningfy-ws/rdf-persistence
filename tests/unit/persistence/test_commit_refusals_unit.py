"""The refusals of a commit: why a failed confirmation is refused (split-the-session D-1)."""

import pytest
from rdflib import Graph, Literal

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.commit_refusals import CommitRefusals
from rdf_persistence.persistence.services.write_request import absent
from rdf_persistence.schema.services import vocabulary as v
from tests.toy import book_iri
from tests.unit.persistence.conftest import COMMIT_DATABASE, CommitParts

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)

BOOK = book_iri(1)


async def test_an_add_whose_graph_now_holds_another_version_is_a_conflict(
    commit_parts: CommitParts,
):  # TC-4.2d
    store, scope, rules, ledger = (
        commit_parts.store,
        commit_parts.scope,
        commit_parts.rules,
        commit_parts.ledger,
    )
    graph = ledger.claim(BOOK)
    parts = (absent(graph, 0), "INSERT DATA {}")
    ledger.collect(BOOK, graph, None, "v1", parts, term(graph), (None, None))
    held = Graph(identifier=graph)
    held.add((graph, v.VERSION, Literal("v2")))
    await store.put_graph(COMMIT_DATABASE, graph, held)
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
