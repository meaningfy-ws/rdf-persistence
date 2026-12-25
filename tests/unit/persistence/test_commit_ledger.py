"""The ledger of a transaction: what it collects, and what it refuses (split-the-session D-1)."""

import pytest
from rdflib import RDF, Literal, URIRef

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import AggregateKey
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.unique_keys import KeyClaim
from rdf_persistence.persistence.services.write_request import absent, at_version, changed_text
from tests.toy import book_iri
from tests.unit.persistence.conftest import CommitParts

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)

BOOK = book_iri(1)
OTHER = book_iri(2)
GONE = book_iri(3)


@pytest.fixture
def ledger(commit_parts: CommitParts) -> Ledger:
    return commit_parts.ledger


def _collect(ledger: Ledger, iri: str, read_at: str | None, wrote: str | None) -> None:
    graph = ledger.claim(iri)
    guard = absent(graph, len(ledger.roots)) if read_at is None else at_version(graph, read_at)
    ledger.collect(iri, graph, read_at, wrote, (guard, "INSERT DATA {}"), term(graph), (None, None))


def test_relying_twice_on_one_version_collects_one_guard(ledger):  # TC-4.1a
    ledger.rely_on(BOOK, "v1")
    ledger.rely_on(BOOK, "v1")

    assert len(ledger.guards) == 1, f"the guards collected: {ledger.guards}"


def test_relying_on_two_versions_of_one_graph_is_a_conflict(ledger):  # TC-4.1b
    ledger.rely_on(BOOK, "v1")

    with pytest.raises(Conflict) as raised:
        ledger.rely_on(BOOK, "v2")

    assert raised.value.iris == (BOOK,), f"the conflict names {raised.value.iris}"
    assert changed_text(BOOK, "v2") in str(raised.value), f"the message is {raised.value}"


def test_a_second_claim_is_refused_once_a_change_on_the_graph_is_collected(ledger):  # TC-4.1c
    graph = ledger.claim(BOOK)
    assert ledger.claim(BOOK) == graph, "a claim alone records nothing"
    _collect(ledger, BOOK, None, "v1")

    with pytest.raises(ValueError, match="already has a change in this transaction"):
        ledger.claim(BOOK)


@pytest.mark.parametrize(
    "request_guard",
    [
        pytest.param(lambda ledger: ledger.rely_on(BOOK, "v1"), id="rely_on"),
        pytest.param(lambda ledger: ledger.rely_on_absent(str(RDF.Property), []), id="absent"),
        pytest.param(lambda ledger: ledger.claim(BOOK), id="claim"),
        pytest.param(lambda ledger: ledger.require_present(BOOK), id="present"),
        pytest.param(lambda ledger: ledger.allow_state(BOOK, "s"), id="state"),
        pytest.param(lambda ledger: ledger.allow_assignees(BOOK, []), id="assignees"),
        pytest.param(lambda ledger: ledger.require_match(BOOK, "c", []), id="match"),
    ],
)
def test_no_guard_is_taken_after_the_block_ends(ledger, request_guard):  # TC-4.1d
    ledger.end()

    with pytest.raises(RuntimeError, match="the transaction has ended"):
        request_guard(ledger)


def test_the_activity_iri_is_placed_once(ledger):  # TC-4.1g
    first = ledger.placed_activity()
    second = ledger.placed_activity()

    assert first == second, f"two placements: {first} and {second}"


def test_one_call_collects_a_write_and_keeps_its_triples_and_key_claims(ledger):
    ledger.read_cache[BOOK] = object()  # a reader's model of the root
    ledger.read_cache[OTHER] = object()
    graph = ledger.claim(BOOK)
    triples = [(URIRef(BOOK), RDF.type, URIRef(OTHER))]
    key = AggregateKey(key_name="k", root_class=str(OTHER), key_predicates=[str(RDF.type)])
    claim = KeyClaim(key, BOOK, (Literal("k"),))
    parts = (absent(graph, 0), "INSERT DATA {}")

    ledger.collect_write(
        BOOK, graph, None, "v1", parts, term(graph), (None, None), triples, [claim]
    )

    assert ledger.roots == {graph: BOOK}, f"roots: {ledger.roots}"
    assert ledger.collected == {BOOK: tuple(triples)}, f"collected: {ledger.collected}"
    assert ledger.key_claims == [claim], f"key claims: {ledger.key_claims}"
    assert BOOK not in ledger.read_cache, "the read of the written root is dropped"
    assert OTHER in ledger.read_cache, "the read of another root stays"


def test_a_removal_drops_the_cached_read_of_its_root(ledger):
    ledger.read_cache[BOOK] = object()

    _collect(ledger, BOOK, "v1", None)

    assert BOOK not in ledger.read_cache, "the read of the removed root is dropped"


def test_the_ended_ledger_refuses_a_change(ledger):
    ledger.end()

    with pytest.raises(RuntimeError, match="the transaction has ended"):
        ledger.require_open()


def test_the_removed_roots_are_those_of_the_removed_graphs_only(ledger):
    _collect(ledger, BOOK, None, "v1")
    _collect(ledger, OTHER, "v1", "v2")
    _collect(ledger, GONE, "v1", None)

    assert ledger.removed == frozenset({GONE}), f"removed: {ledger.removed}"
    assert ledger.removed == frozenset(ledger.removed_graphs().values()), "one home for them"
