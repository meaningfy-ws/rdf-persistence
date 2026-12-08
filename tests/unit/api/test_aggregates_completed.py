"""A replace is parsed, completed with what its caller may not read, then validated (fine-grained-access D-5, DD-18).

The service runs over a real guarded session on the fake store; ``Documents.validate`` is recorded, not replaced,
so the test sees the graph the shapes were asked about. Both writes that replace are covered: ``replace`` and
the replace of ``write_all``.
"""

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody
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
from tests.toy import TENANT, TOY_SCHEMA, book_iri, caller, dune, graph_of, held, role, toy_mapper
from tests.unit.api.iri_policy_helpers import TenancyDouble

pytestmark = pytest.mark.spec(
    "rp-access",
    "Writes keep hidden slots and refuse changes to frozen ones",
    "a replace without the hidden slot keeps it",
)

ADA = Principal(id="https://example.org/people/ada")
FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
POLICY = AccessPolicy.from_document(
    load_policy(FIXTURES / "library.slots.policy.yaml")
).with_slot_rules(load_schema(TOY_SCHEMA))
B1 = book_iri(1)
NOTES = URIRef("https://example.org/ns/library#note")
NOTE = URIRef("https://example.org/ns/library#Note")
EDITOR = held(role("reader"), role("editor", graph_of(B1)))


class RecordingDocuments:
    """``Documents`` that remembers each graph it was asked to validate, and passes every call on."""

    def __init__(self, inner: Documents) -> None:
        self.inner = inner
        self.validated: list[Graph] = []

    async def validate(self, graph: Graph) -> None:
        self.validated.append(graph)
        await self.inner.validate(graph)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


class World:
    """b1 stored in system reach, and a service whose every session is the editor's."""

    def __init__(self, documents: Documents) -> None:
        self.documents = RecordingDocuments(documents)
        self.store = FakeStore()
        self.session: Session | None = None
        self.aggregates = Aggregates(
            self.documents,  # type: ignore[arg-type]
            TenancyDouble(lambda: self.session),  # type: ignore[arg-type]
        )
        self.cls = documents.aggregates["books"]

    def open(self, guard: CallerGuard | None) -> Session:
        return Session(
            self.store,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=ADA,
            clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
            iris=DEFAULT_IRIS,
            guard=guard,
        )

    def guard(self) -> CallerGuard:
        """The editor's guard, with the reader of a root's stored graph the commit check on slots asks (D-6)."""

        async def stored(root: str) -> Graph:
            graph, _, _ = await self.open(None).stored_graph(root)
            return graph

        return CallerGuard(POLICY, caller(), EDITOR, stored=stored)

    async def seed(self) -> tuple[str, str]:
        """The JSON body the editor sees of b1, and b1's version; the notes and ``published`` are stored, not in it."""
        await self.store.create_dataset(FAKE_DATABASE)
        await self.open(None).add_graph(
            B1, toy_mapper().to_triples(dune(B1, published="2020-01-01", chapters=1))
        )
        self.session = self.open(self.guard())
        graph, graph_iri, version = await self.aggregates.read(
            TENANT, ADA, B1, self.cls, guard=None
        )
        return await self.documents.render(graph, graph_iri, self.cls, JSON), version


async def replaced(w: World, body: str, version: str) -> None:
    await w.aggregates.replace(
        TENANT,
        ADA,
        w.cls,
        B1,
        body.encode(),
        JSON,
        version,
        guard=CallerGuard(POLICY, caller(), EDITOR),
    )


async def written_all(w: World, body: str, version: str) -> None:
    put = PlannedWrite(
        planned_method=WriteMethod.PUT,
        planned_rp_path="books",
        planned_iri=B1,
        planned_version=version,
        planned_body=body,
    )
    await w.aggregates.write_all(
        TENANT,
        ADA,
        [put],
        at=lambda i: None,
        guard=CallerGuard(POLICY, caller(), EDITOR),
        readable=None,
    )


Write = Callable[[World, str, str], Awaitable[None]]
WRITES = [pytest.param(replaced, id="replace"), pytest.param(written_all, id="write-all")]


@pytest.mark.parametrize("write", WRITES)
async def test_validation_sees_the_completed_graph(documents: Documents, write: Write) -> None:
    """TC-2.1-7: the shapes are asked about the body with the chapter's notes and the note's triples put back."""
    w = World(documents)
    body, version = await w.seed()
    assert "notes" not in body, "the editor's body has no notes"

    await write(w, body, version)

    (validated,) = w.documents.validated
    assert list(validated.triples((None, NOTES, None))), "the notes link is in the validated graph"
    assert list(validated.subjects(RDF.type, NOTE)), "and the note's own triples"


@pytest.mark.parametrize("write", WRITES)
async def test_a_completed_graph_that_fails_validation_names_no_slot(
    documents: Documents, write: Write
) -> None:
    """TC-2.1-8: the body lacks its label; the refusal says only that it does not conform."""
    w = World(documents)
    body, version = await w.seed()
    invalid = json.dumps({k: v for k, v in json.loads(body).items() if k != "label"})

    with pytest.raises(InvalidBody) as raised:
        await write(w, invalid, version)

    assert str(raised.value) == "the body does not conform", "no slot, no value"
