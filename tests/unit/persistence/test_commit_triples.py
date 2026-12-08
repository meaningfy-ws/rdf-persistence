"""A commit tells the guard the triples it writes for each created or replaced root (fine-grained-access D-6, DD-8)."""

import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from rdf_persistence.persistence.services.generated.rp_persistence_services import ChangeKind
from tests.toy import dune, toy_mapper
from tests.unit.persistence.scope_guard_helpers import (
    B2,
    B3,
    B4,
    RecordingGuard,
    open_books,
    stored,
)

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")


async def test_a_change_carries_the_triples_it_writes_unless_it_removes(store) -> None:
    """TC-2.2: ``triples`` is the root's collected graph for CREATED and REPLACED, none for REMOVED."""
    guard = RecordingGuard()
    versions = await stored(store, B2, B3)
    created, replaced = (
        toy_mapper().to_triples(dune(B4, chapters=1)),
        toy_mapper().to_triples(dune(B2)),
    )
    async with open_books(store, guard=guard) as session, session.transaction() as transaction:
        await transaction.add_graph(B4, created)
        await transaction.replace_graph(B2, replaced, versions[B2])
        await transaction.remove(B3, versions[B3])
    [(_, changes, _)] = guard.commits()
    by_kind = {c.kind: c for c in changes}
    assert isomorphic(by_kind[ChangeKind.CREATED].triples, _graph(created)), "created"
    assert isomorphic(by_kind[ChangeKind.REPLACED].triples, _graph(replaced)), "replaced"
    assert by_kind[ChangeKind.REMOVED].triples is None, "a removal writes no triples"


def _graph(triples) -> Graph:
    graph = Graph()
    for triple in triples:
        graph.add(triple)
    return graph
