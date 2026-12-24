"""What a commit's parts hand on: the classes it leaves, the probe and the write guards' context."""

from types import SimpleNamespace

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.persistence.services.commit_types import (
    CommitProbe,
    pending_types,
    types_as_left,
)
from rdf_persistence.persistence.services.write_request import NEVER_STORED
from tests.toy import BOOK_CLASS, book_iri

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)

WRITTEN, REMOVED, STORED, GONE = (book_iri(n) for n in range(1, 5))
OTHER_CLASS = URIRef("https://example.org/ns/library#Other")
TITLE = URIRef("https://example.org/ns/library#title")


def typed(root: str) -> tuple:
    """The root typed, and two statements that give it no class."""
    return (
        (URIRef(root), RDF.type, BOOK_CLASS),
        (URIRef(root), TITLE, OTHER_CLASS),
        (URIRef(f"{root}#part"), RDF.type, OTHER_CLASS),
    )


def head_reader(asked: list):
    """A heads read that knows only ``STORED``."""

    async def read(iris):
        asked.append(list(iris))
        return [
            SimpleNamespace(head_iri=URIRef(iri), head_types=[str(OTHER_CLASS)])
            for iri in iris
            if iri == STORED
        ]

    return read


def test_pending_types_are_the_classes_written_of_the_root_alone():
    assert pending_types(WRITTEN, typed(WRITTEN)) == {str(BOOK_CLASS)}, "only the root's rdf:type"


async def test_types_as_left_overlays_the_commit_on_the_stored_roots():
    asked, relied = [], []

    found = await types_as_left(
        [WRITTEN, REMOVED, STORED, STORED, GONE],
        {WRITTEN: typed(WRITTEN)},
        {REMOVED},
        head_reader(asked),
        relied.append,
    )

    assert found == {WRITTEN: {str(BOOK_CLASS)}, STORED: {str(OTHER_CLASS)}}, "left as aggregates"
    assert asked == [[STORED, GONE]], "one read, of the roots neither written nor removed"
    assert relied == [STORED], "only a stored root is relied on"


async def test_types_as_left_reads_nothing_when_the_commit_writes_every_target():
    asked: list = []

    await types_as_left([WRITTEN], {WRITTEN: typed(WRITTEN)}, set(), head_reader(asked))

    assert asked == [], "no root left to read"


@pytest.mark.parametrize(
    ("root", "stale"),
    [(WRITTEN, True), (STORED, False), (GONE, False)],
    ids=["read-stale", "read-current", "untouched"],
)
def test_the_probe_says_which_change_was_read_stale(commit_parts, root, stale):
    ledger = commit_parts.ledger
    ledger.read_at[ledger.scope.graph(WRITTEN)] = NEVER_STORED
    ledger.read_at[ledger.scope.graph(STORED)] = "v1"

    assert CommitProbe(ledger, head_reader([])).is_stale(root) is stale, "stale only as read"


async def test_the_probe_reads_types_as_the_ledger_leaves_them(commit_parts):
    ledger, asked = commit_parts.ledger, []
    ledger.collected[WRITTEN] = typed(WRITTEN)
    ledger.roots[ledger.scope.graph(REMOVED)] = REMOVED  # no token written: a removal

    found = await CommitProbe(ledger, head_reader(asked)).types_as_left([WRITTEN, REMOVED, STORED])

    assert found == {WRITTEN: {str(BOOK_CLASS)}, STORED: {str(OTHER_CLASS)}}, "the ledger's view"
    assert asked == [[STORED]], "the written and removed roots are not read"
    assert list(ledger.required) == [ledger.scope.graph(STORED)], "the commit relies on the read"


async def test_a_check_deferred_through_the_probe_runs_on_the_whole_commit(commit_parts):
    ledger, seen = commit_parts.ledger, []
    ledger.collected[WRITTEN] = typed(WRITTEN)
    ledger.roots[ledger.scope.graph(REMOVED)] = REMOVED

    async def check(view):
        seen.append((dict(view.collected), view.removed))

    CommitProbe(ledger, head_reader([])).defer(check)
    await ledger.run_deferred()

    assert seen == [({WRITTEN: typed(WRITTEN)}, {REMOVED})], "the check sees writes and removals"


@pytest.mark.parametrize(
    ("given", "from_ledger"),
    [
        ("collected", lambda ledger: ledger.collected),
        ("removed", lambda ledger: ledger.removed),
        ("read_cache", lambda ledger: ledger.read_cache),
        ("rely_on", lambda ledger: ledger.rely_on),
        ("rely_on_absent", lambda ledger: ledger.rely_on_absent),
        ("defer", lambda ledger: ledger.defer),
        ("require_present", lambda ledger: ledger.require_present),
    ],
)
def test_a_guard_context_hands_the_guard_the_transaction(commit_parts, given, from_ledger):
    ledger = commit_parts.ledger
    ledger.collected[WRITTEN] = typed(WRITTEN)
    ledger.roots[ledger.scope.graph(REMOVED)] = REMOVED

    ledger.read_cache[WRITTEN] = Tracked()

    context = ledger.guard_context()

    assert getattr(context, given) == from_ledger(ledger), f"{given} is the transaction's own"
