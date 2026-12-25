"""Which refusal a commit that did not go through gets, and what it names."""

from uuid import UUID

import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, KeyConflict
from rdf_persistence.core.domain.generated.rp_core import AggregateKey
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.dependence import pointed_whole
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import Served
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import BOOK_CLASS, book_iri
from tests.unit.persistence.dependent_helpers import (
    A1,
    LINK,
    OF_AUDIT,
    R1,
    audit,
    new_store,
    opened,
    result,
)

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)

B1, B2 = book_iri(1), book_iri(2)
CODE = URIRef("https://example.org/ns/library#code")
EDITION = URIRef("https://example.org/ns/library#edition")
COMMAND = f"urn:uuid:{UUID(int=7)}"


def served() -> Served:
    return Served(Activity(id=COMMAND), [], [v.ACTIVITY])


@pytest.mark.parametrize(
    "triples",
    [
        result(R1, A1, f"{A1}-other"),
        [(URIRef(R1), OF_AUDIT, Literal(A1))],
        result(R1, R1),
    ],
    ids=["two-wholes", "not-an-iri", "itself"],
)
def test_a_part_with_a_bad_pointer_is_refused_by_name(triples):
    with pytest.raises(InvalidBody) as refused:
        pointed_whole(R1, triples, LINK)

    assert R1 in str(refused.value), "the message names the part"


def book(iri: str, *, other_subject_has_an_edition: bool = False) -> list:
    triples = [(URIRef(iri), RDF.type, BOOK_CLASS), (URIRef(iri), CODE, Literal("d"))]
    if other_subject_has_an_edition:
        triples.append((URIRef(f"{iri}#part"), EDITION, Literal("2")))
    return triples


@pytest.mark.spec("rp-aggregate-store", "Unique keys hold across the aggregates of a tenant")
async def test_an_absent_key_value_is_the_roots_own_whatever_its_parts_state(store):
    key = AggregateKey(
        key_name="code",
        root_class=str(BOOK_CLASS),
        key_predicates=[str(CODE), str(EDITION)],
        key_counts_absent=True,
    )
    async with opened(store, keys=(key,)) as session:
        await session.add_graph(B1, book(B1, other_subject_has_an_edition=True))

        with pytest.raises(KeyConflict):
            await session.add_graph(B2, book(B2))


async def test_a_required_whole_removed_meanwhile_is_a_conflict_not_a_missing_whole():
    store = await new_store()
    async with opened(store) as session:
        version = await session.add_graph(A1, audit(A1))

        async def remove_it():
            async with opened(store, "bob") as other:
                await other.remove(A1, version)

        with pytest.raises(Conflict) as refused:
            async with session.transaction() as t:
                await t.add_graph(R1, result(R1, A1))
                t._require_present(A1)
                store.before_update = remove_it

    assert refused.value.iris == (A1,), "the presence guard's refusal"


async def test_a_lost_race_does_not_blame_a_served_activity_that_is_free(store):
    untracked = Graph()
    untracked.add((URIRef(B1), RDF.type, BOOK_CLASS))
    await store.put_graph(FAKE_DATABASE, graph_iri(B1), untracked)
    async with opened(store) as session:
        with pytest.raises(Conflict) as refused:
            await session.add_graph(B1, book(B1), served=served())

    assert session.outbox.activity_iri(COMMAND) not in str(refused.value), "it was not taken"


async def test_a_served_removal_records_the_command(store):
    async with opened(store) as session:
        version = await session.add_graph(B1, book(B1))

        await session.remove(B1, version, served())

        activity = session.outbox.activity_iri(COMMAND)
        assert await session.outbox.is_recorded(activity), "the command is the commit's activity"
