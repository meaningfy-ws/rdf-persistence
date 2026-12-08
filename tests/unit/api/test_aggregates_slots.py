"""``Aggregates`` reads for itself unfiltered and serves the caller's view (fine-grained-access DD-3, DD-10).

An internal read (to compare, merge, check a class, decide a version, remove) is ``stored_graph``; a read
whose graph goes back to the caller as the response is ``get_graph``. The session is a real one over the fake
store, wrapped to record which of the two reads the service made; the kit test builds the kit with the slots
policy file and asks the guard it hands out.
"""

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from rdflib import Graph, URIRef

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    PolicyDocument,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.collaboration.services.aggregate_validators import WriteTransformers
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import TENANT, TOY_SCHEMA, book_iri, caller, dune, held, role, toy_mapper
from tests.toy_service import ToyService
from tests.unit.api.iri_policy_helpers import TenancyDouble

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

ADA = Principal(id="https://example.org/people/ada")
FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
SLOTS_POLICY = FIXTURES / "library.slots.policy.yaml"
VIEW = load_schema(TOY_SCHEMA)
POLICY = AccessPolicy.from_document(load_policy(SLOTS_POLICY)).with_slot_rules(VIEW)
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
B1 = book_iri(1)


class Spy:
    """A session that records which graph read the service made, and passes every call on."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.reads: list[str] = []

    async def get_graph(self, iri: str):
        self.reads.append("get_graph")
        return await self.session.get_graph(iri)

    async def stored_graph(self, iri: str):
        self.reads.append("stored_graph")
        return await self.session.stored_graph(iri)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.session, name)


def decoded(*args: object) -> None:
    return None


def keep_label(old: object, body: dict, who: object, reader: object) -> dict:
    return {"label": body["label"]}


class World:
    def __init__(self, documents: Documents, *, transformed: bool = False) -> None:
        self.documents = documents
        self.store = FakeStore()
        self.spy: Spy | None = None
        transformers = (
            WriteTransformers(
                VIEW,
                {"Author": [keep_label]},
                TOY_SCHEMA.parent,
                decode=decoded,  # type: ignore[arg-type]
                written=["Author"],
                tenant_root="Library",
            )
            if transformed
            else None
        )
        self.aggregates = Aggregates(
            documents,
            TenancyDouble(lambda: self.spy),  # type: ignore[arg-type]
            transformers=transformers,
        )

    def session(self, guard: CallerGuard | None = None) -> Session:
        return Session(
            self.store,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=ADA,
            clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
            iris=DEFAULT_IRIS,
            guard=guard,
        )

    async def open(self) -> None:
        await self.store.create_dataset(FAKE_DATABASE)
        self.spy = Spy(self.session())

    async def seed(self, rp_path: str, label: str = "A") -> tuple[str, str]:
        iri, (_, _, version) = await self.aggregates.create(
            TENANT,
            ADA,
            self.documents.aggregates[rp_path],
            rp_path,
            json.dumps({"label": label, "description": "d"}).encode(),
            JSON,
            guard=None,
        )
        assert self.spy is not None
        self.spy.reads.clear()
        return iri, version


def body_of(iri: str, label: str = "B") -> bytes:
    return json.dumps({"id": iri, "label": label, "description": "d"}).encode()


def put(rp_path: str, iri: str, version: str) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.PUT,
        planned_rp_path=rp_path,
        planned_iri=iri,
        planned_version=version,
        planned_body=body_of(iri).decode(),
    )


def delete(rp_path: str, iri: str, version: str) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.DELETE,
        planned_rp_path=rp_path,
        planned_iri=iri,
        planned_version=version,
    )


async def replace(w: World, path: str, iri: str, version: str) -> None:
    await w.aggregates.replace(
        TENANT, ADA, w.documents.aggregates[path], iri, body_of(iri), JSON, version, guard=None
    )


async def remove(w: World, path: str, iri: str, version: str) -> None:
    await w.aggregates.remove(TENANT, ADA, iri, version, w.documents.aggregates[path], guard=None)


async def read(w: World, path: str, iri: str, version: str) -> None:
    await w.aggregates.read(TENANT, ADA, iri, w.documents.aggregates[path], guard=None)


async def batch(w: World, path: str, iri: str, version: str, write: Callable = put) -> None:
    await w.aggregates.write_all(
        TENANT, ADA, [write(path, iri, version)], at=lambda i: None, guard=None, readable=None
    )


async def batch_delete(w: World, path: str, iri: str, version: str) -> None:
    await batch(w, path, iri, version, delete)


STORED, SERVED = "stored_graph", "get_graph"
Operation = Callable[[World, str, str, str], Awaitable[None]]
READS: list[tuple[str, str, bool, Operation, list[str]]] = [
    # (id, rp_path, transformed, operation, the reads in order)
    ("replace-compares", "authors", False, replace, [STORED, SERVED]),
    ("replace-class-then-compares", "magazines", False, replace, [STORED, STORED, SERVED]),
    ("replace-transformer-old", "authors", True, replace, [STORED, STORED, SERVED]),
    ("remove-checks-class", "authors", False, remove, [STORED]),
    ("batch-replace", "authors", False, batch, [STORED]),
    ("batch-delete", "authors", False, batch_delete, [STORED]),
    ("read-is-served", "authors", False, read, [SERVED]),
]


@pytest.mark.parametrize(
    ("path", "transformed", "operation", "expected"),
    [pytest.param(p, t, o, e, id=i) for i, p, t, o, e in READS],
)
async def test_an_internal_read_is_unfiltered_and_a_served_read_is_the_callers_view(
    documents: Documents, path: str, transformed: bool, operation: Operation, expected: list[str]
) -> None:
    """TC-1.3-6: each internal read is ``stored_graph``; the graph sent back (``read``, a replace's answer) is ``get_graph``."""
    world = World(documents, transformed=transformed)
    await world.open()
    iri, version = await world.seed(path)

    await operation(world, path, iri, version)

    assert world.spy is not None
    assert world.spy.reads == expected, "the reads, in order"


async def test_create_answers_with_the_callers_view(documents: Documents) -> None:
    """A create's answer is the graph served back: ``get_graph``."""
    world = World(documents)
    await world.open()
    await world.aggregates.create(
        TENANT,
        ADA,
        documents.aggregates["authors"],
        "authors",
        b'{"label": "A", "description": "d"}',
        JSON,
        guard=None,
    )
    assert world.spy is not None
    assert world.spy.reads == [SERVED], "the served read"


async def test_a_served_read_hides_the_protected_slot_from_a_reader(documents: Documents) -> None:
    """The read a route answers with is the filtered view; the same service in system reach sees it."""
    world = World(documents)
    await world.open()
    await world.session().add_graph(B1, toy_mapper().to_triples(dune(B1, published="2020-01-01")))
    seen = {}
    for name, guard in (
        ("reader", CallerGuard(POLICY, caller(), held(role("reader")))),
        ("librarian", CallerGuard(POLICY, caller(), held(role("librarian")))),
    ):
        world.spy = Spy(world.session(guard))
        graph, _, _ = await world.aggregates.read(
            TENANT, ADA, B1, documents.aggregates["books"], guard=None
        )
        seen[name] = bool(list(graph.triples((None, PUBLISHED, None))))
    assert seen == {"reader": False, "librarian": True}, "published is shown to the librarian only"


@pytest.mark.parametrize(
    ("document", "hides"),
    [
        pytest.param(load_policy(SLOTS_POLICY), True, id="slots-resolved"),
        pytest.param(
            load_policy(SLOTS_POLICY).model_copy(update={"slots": None}),
            False,
            id="no-slots-unchanged",
        ),
    ],
)
def test_the_kit_policy_carries_the_resolved_slot_rules(
    document: PolicyDocument, hides: bool
) -> None:
    """DD-10: a kit built on a policy file with slots hides ``published`` from a reader; one without behaves as before."""
    # the toy's review workflow names ``reviewer`` (DD-9), which the slots policy file does not define
    reviewer = RoleDefinition(
        role="reviewer",
        level=RoleLevel.TENANT,
        actions=[Action.ANNOTATE],
        relation=RelationCondition.ASSIGNEE,
    )
    with_reviewer = document.model_copy(update={"roles": [*document.roles, reviewer]})
    toy = ToyService(rules=AccessPolicy.from_document(with_reviewer))
    graph = Graph()
    for triple in toy_mapper().to_triples(dune(B1, published="2020-01-01")):
        graph.add(triple)
    shown = {}
    for name in ("reader", "librarian"):
        guard = toy.kit.guard(caller(), held(role(name)))
        shown[name] = bool(list(guard.visible(B1, graph).triples((None, PUBLISHED, None))))

    assert toy.kit.policy.has_slot_rules is hides, "the kit's policy has the resolved rules"
    assert shown == {"reader": not hides, "librarian": True}, "what each role is shown"
