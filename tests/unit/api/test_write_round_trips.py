"""A generic write opens one tenant session and reads the aggregate's graph once before it writes (robustness-at-run-time D-4, DEC-3, DD-12, DD-13).

The service runs over the fake store. ``Aggregates`` is called directly, so the sessions the route's
own checks open are not counted: only the sessions of the write. A session is counted by a pass-through
spy on the real tenancy; a read is counted from what the fake store was sent for the aggregate's graph.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic

from rdf_persistence import NotFound
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.aggregate_reads import READ_GRAPH
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import TENANT, TOY_SCHEMA, book_iri, caller, dune, graph_of, held, role, toy_mapper
from tests.toy_service import principal_of
from tests.unit.api.subclass_issue import Issue, store
from tests.unit.api.tenant_requests import put_root
from tests.unit.api.write_transformer_scene import SwitchableRule, scene_keyed, scene_with

pytestmark = pytest.mark.spec("rp-service-api", "A generic write reads the aggregate once")

TITLE = "A generic write reads the aggregate once"
REPLACE = "a replace of a class with a descendant and a write transformer"
CREATE = "a create with a write transformer"
OTHER_CLASS = "an aggregate of another class"
HIDDEN = "a replace by a caller with hidden slots"
BATCH = "a batch of writes"
ADA = Principal(id="https://example.org/people/ada")
FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"


async def keeps(old: Any, body: dict, principal: Any, reader: Any) -> None:
    return None


def reads_of(fake: Any, iri: str) -> int:
    """How many times the store was asked for the graph of ``iri``."""
    return fake.sent("query").count(fill(READ_GRAPH, graph=term(graph_iri(iri))))


class Sessions:
    """A pass-through spy on ``tenant_session`` of a tenancy: counts the sessions the writer ``ada`` opens.

    The event relay's sessions, in the background, are the toolkit's and are not counted.
    """

    def __init__(self, tenancy: Any, monkeypatch: pytest.MonkeyPatch) -> None:
        self.opened = 0
        real = tenancy.tenant_session

        def counting(tenant: str, principal: Principal, **kwargs: Any) -> Any:
            self.opened += principal == who()
            return real(tenant, principal, **kwargs)

        monkeypatch.setattr(tenancy, "tenant_session", counting)  # X2


def magazine(scene: Any) -> Any:
    return scene.service.kit.view.get_class("Magazine")


def who() -> Principal:
    return Principal(id=principal_of("ada"))


async def replaced(scene: Any, issue: Issue, cls: Any, label: str = "Spring") -> Any:
    data = json.dumps({"id": issue.iri, "label": label}).encode()
    return await scene.service.kit.aggregates.replace(
        scene.tenant_iri, who(), cls, issue.iri, data, JSON, issue.version, guard=None
    )


@pytest.fixture
async def family():
    """A scene whose magazines (a class with a descendant) have a write transformer, and a stored special issue."""
    async with scene_keyed({"Magazine": [keeps]}) as (scene, _):
        stored = await store(scene, "SpecialIssue", {"label": "Winter", "theme": "snow"})
        yield scene, stored


@pytest.mark.spec("rp-service-api", TITLE, REPLACE)
async def test_a_replace_of_a_family_with_a_transformer_opens_one_session(
    family, monkeypatch
) -> None:
    """TC-2.1a: 1 session (was 3); 1 read before the update (was 2) and 1 after."""
    scene, stored = family
    sessions = Sessions(scene.service.kit.tenancy, monkeypatch)
    before = reads_of(scene.service.store, stored.iri)
    await replaced(scene, stored, magazine(scene))
    assert sessions.opened == 1, "sessions of the replace"
    assert reads_of(scene.service.store, stored.iri) - before == 2, "one read before, one after"


@pytest.mark.spec("rp-service-api", TITLE, REPLACE)
async def test_a_replace_of_a_lone_class_opens_one_session(scene, monkeypatch) -> None:
    """TC-2.1b: a class with no descendant and no transformer: 1 session, 1 read before, 1 after."""
    sessions = Sessions(scene.service.kit.tenancy, monkeypatch)
    before = reads_of(scene.service.store, scene.book_iri)
    book = scene.service.kit.view.get_class("Book")
    data = json.dumps({"id": scene.book_iri, "label": "Dune", "description": "A planet."}).encode()
    await scene.service.kit.aggregates.replace(
        scene.tenant_iri, who(), book, scene.book_iri, data, JSON, _version(scene), guard=None
    )
    assert sessions.opened == 1, "sessions of the replace"
    assert reads_of(scene.service.store, scene.book_iri) - before == 2, "one read before, one after"


def _version(scene: Any) -> str:
    return scene.book_etag.strip('"')


@pytest.mark.spec("rp-service-api", TITLE, CREATE)
async def test_a_create_with_a_transformer_opens_one_session(family, monkeypatch) -> None:
    """TC-2.1c: 1 session (was 2)."""
    scene, _ = family
    sessions = Sessions(scene.service.kit.tenancy, monkeypatch)
    await scene.service.kit.aggregates.create(
        scene.tenant_iri,
        who(),
        magazine(scene),
        "magazines",
        json.dumps({"label": "Spring"}).encode(),
        JSON,
        guard=None,
    )
    assert sessions.opened == 1, "sessions of the create"


@pytest.mark.spec("rp-service-api", TITLE, OTHER_CLASS)
async def test_a_replace_at_a_stale_version_conflicts_and_changes_nothing(family) -> None:
    """TC-2.1d: a stale If-Match is a Conflict; the stored graph is as it was."""
    scene, stored = family
    aggregates = scene.service.kit.aggregates
    read = (scene.tenant_iri, who(), stored.iri, magazine(scene))
    before = (await aggregates.read(*read, guard=None))[0]
    stale = Issue(scene, stored.iri, "not-the-version")
    with pytest.raises(Conflict):
        await replaced(scene, stale, magazine(scene))
    after = (await aggregates.read(*read, guard=None))[0]
    assert isomorphic(before, after), "the stored graph is unchanged"


@pytest.mark.spec("rp-service-api", TITLE, OTHER_CLASS)
async def test_a_replace_of_an_aggregate_removed_after_it_was_read_is_not_found(family) -> None:
    """TC-2.1d, second half: another writer removes the aggregate right after the replace's read; NotFound (the write re-checks the store, as before), nothing stored."""
    scene, stored = family
    fake, aggregates = scene.service.store, scene.service.kit.aggregates

    async def another_writer_removes_it() -> None:
        await aggregates.remove(
            scene.tenant_iri, who(), stored.iri, stored.version, magazine(scene), guard=None
        )

    fake.after_read(stored.iri, another_writer_removes_it)
    with pytest.raises(NotFound):
        await replaced(scene, stored, magazine(scene))
    with pytest.raises(NotFound):
        await aggregates.read(scene.tenant_iri, who(), stored.iri, magazine(scene), guard=None)


@pytest.mark.spec("rp-service-api", TITLE, OTHER_CLASS)
@pytest.mark.parametrize(
    ("exists", "refusal"),
    [(True, InvalidBody), (False, NotFound)],
    ids=["stored-invalid-body", "missing-invalid-body"],
)
async def test_a_replace_with_an_invalid_body_is_refused_as_the_aggregate_allows(
    scene, exists: bool, refusal: type[Exception]
) -> None:
    """TC-2.1i (DD-15): a class with no descendant reads the aggregate first; a missing one is NotFound, before the body is judged."""
    unstored = scene.book_iri.rsplit("/", 1)[0] + "/00000000-0000-4000-8000-000000000000"
    iri = scene.book_iri if exists else unstored
    invalid = json.dumps({"id": iri}).encode()  # no label: not a valid Book
    book = scene.service.kit.view.get_class("Book")
    with pytest.raises(refusal):
        await scene.service.kit.aggregates.replace(
            scene.tenant_iri, who(), book, iri, invalid, JSON, _version(scene), guard=None
        )


@pytest.mark.spec("rp-service-api", TITLE, OTHER_CLASS)
async def test_a_replace_naming_an_aggregate_of_another_class_is_not_found_after_one_read(
    family,
) -> None:
    """TC-2.1e: the stored graph is a book; the route's class has a descendant: NotFound, 1 read, no update."""
    scene, _ = family
    other = Issue(scene, scene.book_iri, _version(scene))
    before = reads_of(scene.service.store, scene.book_iri)
    updates = len(scene.service.store.sent("update"))
    with pytest.raises(NotFound):
        await replaced(scene, other, magazine(scene))
    assert reads_of(scene.service.store, scene.book_iri) - before == 1, "one read"
    assert len(scene.service.store.sent("update")) == updates, "no update was sent"


@pytest.mark.spec("rp-service-api", TITLE, OTHER_CLASS)
@pytest.mark.parametrize("batch", [False, True], ids=["replace", "batch"])
async def test_a_lone_class_with_a_transformer_checks_the_stored_class_before_any_rule_runs(
    batch: bool,
) -> None:
    """C1: the stored aggregate is a magazine, the route's class a lone class with a rule: NotFound, the rule not run."""
    rule = SwitchableRule()
    async with scene_with([rule]) as (scene, _):
        other = await store(scene, "Magazine", {"label": "Winter"})
        rule.calls.clear()
        aggregates = scene.service.kit.aggregates
        body = json.dumps({"id": other.iri, "label": "Dune", "description": "A planet."})
        with pytest.raises(NotFound):
            if batch:
                put = PlannedWrite(
                    planned_method=WriteMethod.PUT,
                    planned_rp_path="books",
                    planned_iri=other.iri,
                    planned_version=other.version,
                    planned_body=body,
                )
                await aggregates.write_all(
                    scene.tenant_iri, who(), [put], at=lambda i: None, guard=None, readable=None
                )
            else:
                book = scene.service.kit.view.get_class("Book")
                await aggregates.replace(
                    scene.tenant_iri,
                    who(),
                    book,
                    other.iri,
                    body.encode(),
                    JSON,
                    other.version,
                    guard=None,
                )
        assert rule.calls == [], "the transformer rule did not run"


@pytest.mark.spec("rp-service-api", TITLE, REPLACE)
async def test_a_replace_of_the_tenant_root_is_vetted_and_answered(scene, monkeypatch) -> None:
    """TC-2.1f: the root's validators run once; the answer is the replaced root."""
    tenancy = scene.service.kit.tenancy
    real, vetted = tenancy.vet_root, []

    async def vet(*args: Any, **kwargs: Any) -> Any:
        vetted.append(args[0])
        return await real(*args, **kwargs)

    monkeypatch.setattr(tenancy, "vet_root", vet)  # X2
    response = await put_root(scene, "Ghent", scene.root_etag)
    assert response.status_code == 200, response.text
    assert vetted == [scene.tenant_iri], "vet_root ran once, for the tenant"
    assert response.json()["label"] == "Ghent", "the answer is the replaced root"


@pytest.mark.spec("rp-service-api", TITLE, BATCH)
async def test_a_batch_opens_one_session_and_reads_each_replaced_aggregate_once(
    family, monkeypatch
) -> None:
    """TC-2.1g: a create and two replaces: 1 session (was 7); each replaced aggregate read once in the planning pass."""
    scene, first = family
    second = await store(scene, "SpecialIssue", {"label": "Summer", "theme": "sun"})
    fake = scene.service.store
    sessions = Sessions(scene.service.kit.tenancy, monkeypatch)
    calls: list[tuple[int, int]] = []  # (reads of the first, reads of the second) at each ``at(i)``

    def at(i: int | None) -> None:
        calls.append((reads_of(fake, first.iri), reads_of(fake, second.iri)))

    def put(issue: Issue) -> PlannedWrite:
        return PlannedWrite(
            planned_method=WriteMethod.PUT,
            planned_rp_path="magazines",
            planned_iri=issue.iri,
            planned_version=issue.version,
            planned_body=json.dumps({"id": issue.iri, "label": "Spring"}),
        )

    post = PlannedWrite(
        planned_method=WriteMethod.POST,
        planned_rp_path="magazines",
        planned_body=json.dumps({"label": "Fall"}),
    )
    start = (reads_of(fake, first.iri), reads_of(fake, second.iri))
    await scene.service.kit.aggregates.write_all(
        scene.tenant_iri,
        who(),
        [post, put(first), put(second)],
        at=at,
        guard=None,
        readable=None,
    )
    assert sessions.opened == 1, "sessions of the batch"
    planned = calls[3]  # the first ``at`` of the commit pass: the planning pass is over
    assert (planned[0] - start[0], planned[1] - start[1]) == (1, 1), "reads in the planning pass"


# -- DD-12: a guard with slot rules --

POLICY = AccessPolicy.from_document(
    load_policy(FIXTURES / "library.slots.policy.yaml")
).with_slot_rules(load_schema(TOY_SCHEMA))
B1 = book_iri(1)
NOTES = URIRef("https://example.org/ns/library#note")
EDITOR = held(role("reader"), role("editor", graph_of(B1)))


class CountingTenancy:
    """What ``Aggregates`` needs of a tenancy: every session is the one given, and each is counted."""

    def __init__(self, session: Callable[[], Session]) -> None:
        self.session, self.opened = session, 0

    def tenant_session(self, tenant, principal, *, may_read=None, guard=None):
        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def opened():
            self.opened += 1
            yield self.session()

        return opened()


@pytest.mark.spec("rp-service-api", TITLE, HIDDEN)
async def test_a_replace_under_slot_rules_opens_one_session_and_keeps_the_hidden_slots(
    documents: Documents,
) -> None:
    """TC-2.1h: 1 session (was 2), 1 read before the update (was 2) and 1 after; the editor's hidden notes stay."""
    fake = FakeStore()

    def open_session(guard: CallerGuard | None) -> Session:
        return Session(
            fake,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=ADA,
            clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
            iris=DEFAULT_IRIS,
            guard=guard,
        )

    guard_reads = [0]  # the commit check on slots reads the stored graph itself (D-6)

    async def stored(root: str) -> Graph:
        guard_reads[0] += 1
        return (await open_session(None).stored_graph(root))[0]

    await fake.create_dataset(FAKE_DATABASE)
    await open_session(None).add_graph(
        B1, toy_mapper().to_triples(dune(B1, published="2020-01-01", chapters=1))
    )
    guard = CallerGuard(POLICY, caller(), EDITOR, stored=stored)
    session = open_session(guard)
    tenancy = CountingTenancy(lambda: session)
    aggregates = Aggregates(documents, tenancy)  # type: ignore[arg-type]
    cls = documents.aggregates["books"]
    graph, gname, version = await session.get_graph(B1)
    body = await documents.render(graph, gname, cls, JSON)
    before = reads_of(fake, B1)

    await aggregates.replace(
        TENANT,
        ADA,
        cls,
        B1,
        body.encode(),
        JSON,
        version,
        guard=CallerGuard(POLICY, caller(), EDITOR),
    )

    assert tenancy.opened == 1, "sessions of the replace"
    own = reads_of(fake, B1) - before - guard_reads[0]
    assert own == 2, "one read before the update, one after, besides the guard's own"
    assert list((await stored(B1)).triples((None, NOTES, None))), "the hidden notes are kept"


PLAIN_POLICY = AccessPolicy.from_document(
    load_policy(FIXTURES / "library.slots.policy.yaml").model_copy(update={"slots": []})
).with_slot_rules(load_schema(TOY_SCHEMA))


@pytest.mark.spec("rp-service-api", TITLE, BATCH)
@pytest.mark.parametrize(
    ("policy", "slot_rules", "planning_reads"),
    [(POLICY, True, 1), (PLAIN_POLICY, False, 0)],
    ids=["slot-rules", "no-slot-rules"],
)
async def test_a_batch_put_reads_the_stored_aggregate_in_planning_only_for_slot_rules(
    documents: Documents, policy: AccessPolicy, slot_rules: bool, planning_reads: int
) -> None:
    """R-22: a lone class with no transformer is read in the planning pass only when the guard has slot rules."""
    assert policy.has_slot_rules is slot_rules, "the policy under test"
    fake = FakeStore()
    clock = lambda: datetime(2026, 11, 9, tzinfo=UTC)  # noqa: E731

    def open_session(guard: CallerGuard | None) -> Session:
        return Session(
            fake,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=ADA,
            clock=clock,
            iris=DEFAULT_IRIS,
            guard=guard,
        )

    guard_reads = [0]  # the guard's own reads of the stored graph are not the planning read

    async def stored(root: str) -> Graph:
        guard_reads[0] += 1
        return (await open_session(None).stored_graph(root))[0]

    await fake.create_dataset(FAKE_DATABASE)
    await open_session(None).add_graph(
        B1, toy_mapper().to_triples(dune(B1, published="2020-01-01", chapters=1))
    )
    guard = CallerGuard(policy, caller(), EDITOR, stored=stored)
    tenancy = CountingTenancy(lambda: open_session(guard))
    cls = documents.aggregates["books"]
    graph, gname, version = await open_session(guard).get_graph(B1)
    body = await documents.render(graph, gname, cls, JSON)
    put = PlannedWrite(
        planned_method=WriteMethod.PUT,
        planned_rp_path="books",
        planned_iri=B1,
        planned_version=version,
        planned_body=body,
    )
    start = reads_of(fake, B1)
    reads: list[int] = []

    def at(i: int | None) -> None:
        reads.append(reads_of(fake, B1) - start - guard_reads[0])

    await Aggregates(documents, tenancy).write_all(  # type: ignore[arg-type]
        TENANT, ADA, [put], at=at, guard=guard, readable=None
    )

    assert reads[1] == planning_reads, "stored reads before the commit pass starts"
