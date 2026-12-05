"""The ledger of a transaction: what it collects, and what it refuses (split-the-session D-1)."""

from datetime import UTC, datetime

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import term
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.persistence.services.stored_triples import new_marker
from rdf_persistence.persistence.services.write_request import changed_text
from rdf_persistence.testkit import FakeStore
from tests.toy import TENANT, book_iri

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)

NOW = datetime(2026, 11, 28, tzinfo=UTC)
BOOK = book_iri(1)


def _ledger() -> Ledger:
    scope = SessionScope.of(
        FakeStore(),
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
    return Ledger(scope, rules, served=None, refusing=frozenset(), marker=new_marker(scope.clock()))


def test_relying_twice_on_one_version_collects_one_guard():  # TC-4.1a
    ledger = _ledger()

    ledger.rely_on(BOOK, "v1")
    ledger.rely_on(BOOK, "v1")

    assert len(ledger.guards) == 1, f"the guards collected: {ledger.guards}"


def test_relying_on_two_versions_of_one_graph_is_a_conflict():  # TC-4.1b
    ledger = _ledger()
    ledger.rely_on(BOOK, "v1")

    with pytest.raises(Conflict) as raised:
        ledger.rely_on(BOOK, "v2")

    assert raised.value.iris == (BOOK,), f"the conflict names {raised.value.iris}"
    assert changed_text(BOOK, "v2") in str(raised.value), f"the message is {raised.value}"


def test_a_second_claim_is_refused_once_a_change_on_the_graph_is_collected():  # TC-4.1c
    ledger = _ledger()
    graph = ledger.claim(BOOK)
    assert ledger.claim(BOOK) == graph, "a claim alone records nothing"
    ledger.collect(
        BOOK, graph, None, "v1", (term(URIRef(BOOK)), "INSERT DATA {}"), term(graph), (None, None)
    )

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
def test_no_guard_is_taken_after_the_block_ends(request_guard):  # TC-4.1d
    ledger = _ledger()
    ledger.ended = True

    with pytest.raises(RuntimeError, match="the transaction has ended"):
        request_guard(ledger)


def test_the_activity_iri_is_placed_once():  # TC-4.1g
    ledger = _ledger()

    first = ledger.placed_activity()
    second = ledger.placed_activity()

    assert first == second, f"two placements: {first} and {second}"
