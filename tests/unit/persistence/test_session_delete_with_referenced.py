"""A delete of a root takes the dependents that name it through a marked slot (delete-with-referenced
D-3 to D-5; TC-1.4a to TC-1.4n; rows E1 to E7), on the fake store.

The tree: auditor X, audit A1 with result R1 (``checked_by`` X, a loaded graph L1) and finding F1 of
R1; audit A2 ``led_by`` X is the unmarked referrer. Every refusal reads the store back unchanged.
"""

from types import SimpleNamespace

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge,
    Conflict,
    Forbidden,
    InUse,
    Refused,
)
from rdf_persistence.core.domain.generated.rp_core import DependenceLink
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.persistence.services.dependence import (
    discovered,
    discovery_query,
    late_part_roots_query,
    link_pairs,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import ChangeKind
from rdf_persistence.provenance.domain.generated.rp_provenance import Remove
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.unit.activity_helpers import Hook
from tests.unit.persistence.dependent_helpers import (
    LIB,
    iri,
    is_stored,
    new_store,
    opened,
)
from tests.unit.persistence.referrer_helpers import StubRefusal
from tests.unit.persistence.scope_guard_helpers import RecordingGuard

REQUIREMENT = "A marked dependent goes with the root it references"
pytestmark = pytest.mark.spec("rp-reverse-references", REQUIREMENT, confidence="medium")

AUDITOR, AUDIT, RESULT, FINDING = (
    URIRef(LIB + n) for n in ("Auditor", "Audit", "AuditResult", "AuditFinding")
)
OF_AUDIT, CHECKED_BY, LED_BY, OF_RESULT = (
    URIRef(LIB + n) for n in ("ofAudit", "checkedBy", "ledBy", "ofResult")
)
LINK_R = DependenceLink(
    part_classes=[str(RESULT)],
    pointer=str(OF_AUDIT),
    whole_classes=[str(AUDIT)],
    swept_pointers=[str(CHECKED_BY)],
    swept_classes=[str(AUDITOR)],
)
LINK_F = DependenceLink(
    part_classes=[str(FINDING)], pointer=str(OF_RESULT), whole_classes=[str(RESULT)]
)
LINKS = (LINK_R, LINK_F)
X, X2 = iri("auditors", 1), iri("auditors", 2)
A1, A2 = iri("audits", 1), iri("audits", 2)
R1, R2 = iri("audit-results", 1), iri("audit-results", 2)
F1 = iri("audit-findings", 1)
CITES = URIRef(LIB + "citesFinding")
LOADED = b"<https://example.org/a> <https://example.org/b> <https://example.org/c> ."
REFUSING = StubRefusal(refusing=frozenset({AUDITOR}))


def typed(root: str, cls: URIRef, *more: tuple[URIRef, str]) -> list:
    return [(URIRef(root), RDF.type, cls), *((URIRef(root), p, URIRef(o)) for p, o in more)]


def result(root: str, *auditors: str, audit: str = A1) -> list:
    return typed(root, RESULT, (OF_AUDIT, audit), *((CHECKED_BY, a) for a in auditors))


class Tree:
    x = a1 = r1 = f1 = ""
    loaded: URIRef


async def seeded(session, *auditors: str) -> Tree:
    tree = Tree()
    tree.x = await session.add_graph(X, typed(X, AUDITOR))
    tree.a1 = await session.add_graph(A1, typed(A1, AUDIT))
    tree.loaded = await session.load_graph(R1, LOADED, rdf_format=RdfFormat.TURTLE)
    tree.r1 = await session.add_graph(R1, result(R1, *(auditors or (X,))), [tree.loaded])
    tree.f1 = await session.add_graph(F1, typed(F1, FINDING, (OF_RESULT, R1)))
    return tree


async def led_by_x(session) -> None:
    await session.add_graph(A2, typed(A2, AUDIT, (LED_BY, X)))


async def gone(session, *roots: str) -> list[bool]:
    return [not await is_stored(session, root) for root in roots]


class Granting(RecordingGuard):
    """A guard that grants a delete only on ``deletes``; a ``CASCADED`` part needs no grant."""

    def __init__(self, deletes: set[str], **kwargs) -> None:
        super().__init__(**kwargs)
        self.deletes = deletes

    async def require_commit(self, changes) -> None:
        await super().require_commit(changes)
        for change in changes:
            if change.kind == ChangeKind.REMOVED and change.root not in self.deletes:
                raise Forbidden("delete is not permitted")


class Pinning:
    """A write guard whose delete rule refuses the roots in ``pinned``."""

    def __init__(self, pinned: frozenset[str]) -> None:
        self.pinned = pinned

    async def prepare(
        self, session, iri, triples, stored, allowed_state, *, context, allowed_assignees=None
    ):
        return triples

    async def prepare_remove(self, session, iri, if_version, *, context):
        if iri in self.pinned:
            raise Refused(f"{iri} is pinned", iris=(iri,))


@pytest.fixture
async def store():
    return await new_store()


# --- TC-1.4a: with no mark, the queries are the ones of `develop` -------------------------------
def test_with_no_mark_the_discovery_and_the_guards_are_the_unmarked_ones() -> None:
    plain = DependenceLink(part_classes=["p"], pointer="http://x/p", whole_classes=["w"])
    text = discovery_query([URIRef(A1)], [plain], URIRef("http://x/registry"), 3)
    assert "(MIN(?w) AS ?whole)" in text, "the unmarked select"
    assert "?key" not in text, "no marked key when nothing is marked"
    assert "?by" not in text, "no marked column when nothing is marked"
    assert "VALUES (?t ?pointer) {" in text, "the two-column pairs"
    assert link_pairs([plain]) == link_pairs([plain.model_copy(update={"swept_pointers": []})])
    guard = late_part_roots_query([URIRef(A1)], [], [plain], URIRef("http://x/registry"))
    assert "VALUES (?lt ?lp) {" in guard, "the late-part pairs are the two-column ones"


def test_discovered_reads_both_row_shapes() -> None:
    old = SimpleNamespace(whole="w1", part="p", type="t", version="v")
    marked = SimpleNamespace(key="1 w1", part="p", type="t", version="v")
    assert discovered(old) == ("w1", "p", "t", "v"), "the row of an unmarked discovery"
    assert discovered(marked) == ("w1", "p", "t", "v"), "the whole is read out of the key"


# --- TC-1.4b: the records go with the root --------------------------------------------------------
@pytest.mark.spec(
    "rp-reverse-references", REQUIREMENT, "the records go with B", confidence="medium", part=True
)
async def test_removing_the_root_removes_the_marked_records_in_one_request(store):
    hook = Hook()
    async with opened(store, links=LINKS, removals=REFUSING, on_commit=hook) as session:
        tree = await seeded(session)
        updates = len(store.sent("update"))
        await session.remove(X, tree.x)
        assert await gone(session, X, R1, F1) == [True] * 3, "the root, the record and its part"
        assert await is_stored(session, A1), "the whole of the record stays"
        held = await store.query(FAKE_DATABASE, f"ASK {{ GRAPH <{tree.loaded}> {{ ?s ?p ?o }} }}")
        assert not held.askAnswer, "the loaded graph of the record went with it"
        assert len(store.sent("update")) == updates + 1, "one request"
        activity = hook.calls[-1][0]
        assert isinstance(activity, Remove), "a Remove activity"
        assert sorted(i.entity for i in activity.invalidations or []) == sorted([X, R1, F1])


# --- TC-1.4c ------------------------------------------------------------------------------------
@pytest.mark.spec("rp-reverse-references", REQUIREMENT, "another referrer still refuses")
async def test_an_unmarked_referrer_refuses_and_nothing_is_removed(store):
    async with opened(store, links=LINKS, removals=REFUSING) as session:
        tree = await seeded(session)
        await led_by_x(session)
        updates = len(store.sent("update"))
        with pytest.raises(InUse) as error:
            await session.remove(X, tree.x)
        assert error.value.iris == (X,), "the root is named"
        assert {r[0] for r in error.value.referrers} == {A2}, "the unmarked referrer only"
        assert R1 not in str(error.value), "the record is not named"
        assert await gone(session, X, R1, F1) == [False] * 3, "nothing was removed"
        assert len(store.sent("update")) == updates + 1, "the one refused request"


# --- TC-1.4d ------------------------------------------------------------------------------------
@pytest.mark.spec("rp-reverse-references", REQUIREMENT, "a record the caller may not delete")
async def test_a_record_the_caller_may_not_delete_refuses_without_an_iri(store):
    guard = Granting({X})
    async with opened(store, links=LINKS, removals=REFUSING, guard=guard) as session:
        tree = await seeded(session)
        updates = len(store.sent("update"))
        with pytest.raises(Forbidden) as error:
            await session.remove(X, tree.x)
        assert R1 not in str(error.value), "the record is not named"
        assert X not in str(error.value), "the root is not named"
        assert await gone(session, X, R1, F1) == [False] * 3, "nothing was removed"
        assert len(store.sent("update")) == updates, "nothing was sent"


# --- TC-1.4e ------------------------------------------------------------------------------------
@pytest.mark.spec("rp-reverse-references", REQUIREMENT, "a record naming two roots")
async def test_a_record_naming_two_roots_goes_with_the_first_removed(store):
    async with opened(store, links=LINKS, removals=REFUSING) as session:
        await session.add_graph(X2, typed(X2, AUDITOR))
        tree = await seeded(session, X, X2)
        await session.remove(X, tree.x)
        assert await gone(session, X, R1, F1) == [True] * 3, "the record went with X"
        assert await is_stored(session, X2), "the other root stays"


# --- TC-1.4f ------------------------------------------------------------------------------------
@pytest.mark.spec("rp-reverse-references", REQUIREMENT, "a root that does not refuse")
async def test_a_root_that_does_not_refuse_still_takes_its_marked_records(store):
    async with opened(store, links=LINKS) as session:
        tree = await seeded(session)
        await led_by_x(session)
        await session.remove(X, tree.x)
        assert await gone(session, X, R1, F1) == [True] * 3, "the record went with X"
        assert await is_stored(session, A2), "the unmarked referrer stays"


# --- TC-1.4g ------------------------------------------------------------------------------------
@pytest.mark.spec("rp-reverse-references", REQUIREMENT, "a record written after the read")
async def test_a_record_written_after_discovery_is_a_conflict_naming_the_root(store):
    async with opened(store, links=LINKS) as session, opened(store, "ben", links=LINKS) as other:
        tree = await seeded(session)

        async def add_record() -> None:
            await other.add_graph(R2, result(R2, X))

        store.before_update = add_record
        with pytest.raises(Conflict) as error:
            await session.remove(X, tree.x)
        assert error.value.iris == (X,), "the root is named, never the record"
        assert await gone(session, X, R1, R2) == [False] * 3, "nothing was removed"


# --- TC-1.4h ------------------------------------------------------------------------------------
@pytest.mark.spec("rp-reverse-references", REQUIREMENT, "a record written in the same commit")
async def test_a_record_added_in_the_commit_that_removes_its_root_is_a_conflict_unsent(store):
    async with opened(store, links=LINKS) as session:
        tree = await seeded(session)
        updates = len(store.sent("update"))
        with pytest.raises(Conflict) as error:
            async with session.transaction() as transaction:
                await transaction.add_graph(R2, result(R2, X))
                await transaction.remove(X, tree.x)
        assert error.value.iris == tuple(sorted((R2, X))), "the record and the root are named"
        assert f"{R2} goes with {X}, which the same commit removes" in str(error.value)
        assert len(store.sent("update")) == updates, "nothing was sent"
        assert await is_stored(session, X), "nothing was removed"


# --- TC-1.4i ------------------------------------------------------------------------------------
async def test_a_record_reached_by_pointer_and_by_mark_is_cascaded_once(store):
    guard = RecordingGuard()
    async with opened(store, links=LINKS, guard=guard) as session:
        tree = await seeded(session)
        async with session.transaction() as transaction:
            await transaction.remove(A1, tree.a1)
            await transaction.remove(X, tree.x)
        changes = guard.commits()[-1][1]
        kinds = [c.kind for c in changes if c.root == R1]
        assert kinds == [ChangeKind.CASCADED], "R1 is one change, cascaded from A1"
        assert await gone(session, X, A1, R1, F1) == [True] * 4, "all four went"


# --- TC-1.4j ------------------------------------------------------------------------------------
async def test_the_removal_and_the_swept_records_over_max_roots_are_too_large(store):
    async with opened(store, links=LINKS, max_roots=2) as session:
        tree = await seeded(session)
        updates = len(store.sent("update"))
        with pytest.raises(CommitTooLarge):
            await session.remove(X, tree.x)
        assert len(store.sent("update")) == updates, "nothing was sent"
        assert await is_stored(session, X), "nothing was removed"


# --- TC-1.4k ------------------------------------------------------------------------------------
async def test_a_delete_rule_that_refuses_a_swept_record_refuses_the_delete(store):
    async with opened(store, links=LINKS, guards=Pinning(frozenset({R1}))) as session:
        tree = await seeded(session)
        updates = len(store.sent("update"))
        with pytest.raises(Refused):
            await session.remove(X, tree.x)
        assert len(store.sent("update")) == updates, "nothing was sent"
        assert await gone(session, X, R1) == [False] * 2, "nothing was removed"


# --- TC-1.4l ------------------------------------------------------------------------------------
async def replace_with_x(other, tree):
    await other.replace_graph(R1, result(R1, X), tree.r1)


async def replace_without_x(other, tree):
    await other.replace_graph(R1, result(R1), tree.r1)


async def delete_record(other, tree):
    await other.remove(R1, tree.r1)


@pytest.mark.parametrize("change", [replace_with_x, replace_without_x, delete_record])
async def test_a_record_changed_after_discovery_is_a_conflict_naming_the_root(store, change):
    async with opened(store, links=LINKS) as session, opened(store, "ben", links=LINKS) as other:
        tree = await seeded(session)

        async def act() -> None:
            await change(other, tree)

        store.before_update = act
        with pytest.raises(Conflict) as error:
            await session.remove(X, tree.x)
        assert error.value.iris == (X,), "the root is named, never the record"
        assert f"a part of {X} changed since the delete read it" in str(error.value)
        assert await is_stored(session, X), "nothing was removed"


# --- TC-1.4m ------------------------------------------------------------------------------------
async def test_a_record_replaced_without_the_root_in_the_same_commit_is_kept(store):
    async with opened(store, links=LINKS) as session:
        tree = await seeded(session)
        async with session.transaction() as transaction:
            await transaction.replace_graph(R1, result(R1), tree.r1)
            await transaction.remove(X, tree.x)
        assert await is_stored(session, R1), "the record is kept"
        assert not await is_stored(session, X), "the root is removed"


# --- TC-1.4n ------------------------------------------------------------------------------------
async def test_a_record_the_caller_may_delete_but_not_read_is_never_named(store):
    """The record refuses its own delete (an outside audit cites it): the refusal reaches the caller
    through the root, never through the record."""
    guard = Granting({X, R1}, unreadable=[R1])
    refusing_both = StubRefusal(refusing=frozenset({AUDITOR, RESULT}))
    async with (
        opened(store, "ben", links=LINKS) as other,
        opened(store, links=LINKS, removals=refusing_both, guard=guard) as session,
    ):
        tree = await seeded(other)
        await other.add_graph(A2, typed(A2, AUDIT, (CITES, R1)))
        with pytest.raises(InUse) as error:
            await session.remove(X, tree.x)
        assert R1 not in str(error.value), "the record is not named"
        assert R1 not in error.value.iris, "the record is not in iris"
        assert X in error.value.iris, "the root is named"


async def test_a_record_the_caller_may_not_read_is_never_named_in_a_conflict(store):
    guard = Granting({X, R1}, unreadable=[R1])
    async with (
        opened(store, links=LINKS, removals=REFUSING, guard=guard) as session,
        opened(store, "ben", links=LINKS) as other,
    ):
        tree = await seeded(other)

        async def act() -> None:
            await other.replace_graph(R1, result(R1, X), tree.r1)

        store.before_update = act
        with pytest.raises(Conflict) as error:
            await session.remove(X, tree.x)
        assert R1 not in str(error.value), "the record is not named"
        assert error.value.iris == (X,), "the root is named, never the record"
