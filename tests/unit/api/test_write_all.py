"""``Aggregates.write_all`` plans every write, then commits them as one transaction (PD-12, DEC-8)."""

import json
from datetime import UTC, datetime

import pytest
from rdflib import Dataset, Graph

from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.collaboration.services.rule_types import WriteTransformer
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, InvalidIri, NotFound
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
from tests.toy import TOY_SCHEMA
from tests.unit.api.graph_helpers import same
from tests.unit.api.iri_policy_helpers import TenancyDouble

pytestmark = pytest.mark.spec("rp-service-api", "Several aggregates are written in one transaction")

TENANT = "https://example.org/tenants/t1"
ADA = Principal(id="https://example.org/people/ada")
# Two root classes of the toy library that take a label alone; ``documents`` is the unit conftest's.


class World:
    """A session on a fake store, the service over it, and the marks ``write_all`` made."""

    def __init__(self, documents: Documents, transformers: WriteTransformers | None = None) -> None:
        self.store = FakeStore()
        self.documents = documents
        self.session: Session | None = None
        self.aggregates = Aggregates(
            documents,
            TenancyDouble(lambda: self.session),  # type: ignore[arg-type]
            transformers=transformers,
        )
        self.marks: list[int | None] = []

    async def open(self) -> None:
        await self.store.create_dataset(FAKE_DATABASE)
        self.session = Session(
            self.store,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=ADA,
            clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
            iris=DEFAULT_IRIS,
        )

    async def seed(self, rp_path: str, label: str) -> tuple[str, str]:
        """An aggregate stored through ``create``; answers its IRI and version."""
        iri, (_, _, version) = await self.aggregates.create(
            TENANT,
            ADA,
            self.documents.aggregates[rp_path],
            rp_path,
            json.dumps({"label": label}).encode(),
            JSON,
            guard=None,
        )
        return iri, version

    async def snapshot(self) -> dict[str, Graph]:
        """Every graph of the database, by name."""
        data = Dataset()
        data.parse(data=await self.store.export_quads(FAKE_DATABASE), format="nquads")
        return {str(g.identifier): Graph() + g for g in data.graphs()}

    async def write_all(self, writes: list[PlannedWrite]) -> list[PlannedWrite]:
        return await self.aggregates.write_all(
            TENANT, ADA, writes, at=self.marks.append, guard=None, readable=None
        )


def create(rp_path: str, label: str) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.POST,
        planned_rp_path=rp_path,
        planned_body=json.dumps({"label": label}),
    )


def replace(rp_path: str, iri: str, version: str, label: str) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.PUT,
        planned_rp_path=rp_path,
        planned_iri=iri,
        planned_version=version,
        planned_body=json.dumps({"id": iri, "label": label}),
    )


def delete(rp_path: str, iri: str, version: str) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.DELETE,
        planned_rp_path=rp_path,
        planned_iri=iri,
        planned_version=version,
    )


async def test_a_create_a_replace_and_a_delete_are_stored_in_one_commit(
    documents: Documents,
) -> None:
    world = World(documents)
    await world.open()
    kept, kept_version = await world.seed("authors", "A")
    gone, gone_version = await world.seed("magazines", "B")
    commits_before = len(world.store.sent("update"))

    done = await world.write_all(
        [
            create("authors", "New"),
            replace("authors", kept, kept_version, "A2"),
            delete("magazines", gone, gone_version),
        ]
    )

    assert world.session is not None
    created = done[0].planned_iri
    assert created is not None, "a create answers its minted IRI"
    labels = {
        str(o) for iri in (created, kept) for o in (await world.session.get_graph(iri))[0].objects()
    }
    assert {"New", "A2"} <= labels, "the create and the replace are stored"
    with pytest.raises(NotFound):
        await world.session.get_graph(gone)
    assert len(world.store.sent("update")) == commits_before + 1, "one commit, so one activity"
    assert done[2].planned_version is None, "a delete has no new version"
    assert world.marks == [0, 1, 2, 0, 1, 2, None], "at(i) in each loop, then at(None)"


async def test_a_replace_of_another_class_is_not_found_and_stores_nothing(
    documents: Documents,
) -> None:
    world = World(documents)
    await world.open()
    box, box_version = await world.seed("magazines", "B")
    before = await world.snapshot()

    with pytest.raises(NotFound):
        await world.write_all([create("authors", "New"), replace("authors", box, box_version, "X")])

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == 1, "the refusal names the second write"


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "an invalid body in one operation",
    confidence="medium",
    part=True,
)
async def test_an_invalid_body_in_the_second_write_names_its_index(documents: Documents) -> None:
    world = World(documents)
    await world.open()
    before = await world.snapshot()
    bad = PlannedWrite(
        planned_method=WriteMethod.POST,
        planned_rp_path="authors",
        planned_body=json.dumps({"nope": 1}),
    )

    with pytest.raises(InvalidBody):
        await world.write_all([create("authors", "New"), bad])

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == 1, "the refusal names the second write"


async def test_a_reference_to_another_tenants_aggregate_is_refused_in_a_transaction(  # #884
    documents: Documents,
) -> None:
    world = World(documents)
    await world.open()
    before = await world.snapshot()
    foreign = str(DEFAULT_IRIS.mint_aggregate("https://example.org/tenants/t2", "shelf", "shelves"))
    book = PlannedWrite(
        planned_method=WriteMethod.POST,
        planned_rp_path="books",
        planned_body=json.dumps({"label": "Dune", "description": "A planet.", "shelf": foreign}),
    )

    with pytest.raises(InvalidBody, match="shelf"):
        await world.write_all([book])

    assert same(before, await world.snapshot()), "nothing was stored"


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", confidence="medium"
)
@pytest.mark.parametrize(
    ("names_second", "last"),
    [(True, 1), (False, None)],
    ids=["a planned IRI", "no planned IRI"],
)
async def test_a_commit_conflict_names_the_operation_it_lists(
    documents: Documents, names_second: bool, last: int | None
) -> None:
    world = World(documents)
    await world.open()
    first, first_version = await world.seed("authors", "A")
    second, second_version = await world.seed("magazines", "B")
    before = await world.snapshot()
    world.store.on("update", Conflict("lost", iris=(second if names_second else TENANT,)))

    with pytest.raises(Conflict):
        await world.write_all(
            [
                replace("authors", first, first_version, "A2"),
                replace("magazines", second, second_version, "B2"),
            ]
        )

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == last, "the last mark is the conflicting write, or None"


# -- write transformers in a batch (generic-write-contract PD-7) --


def label_from_description(old: object, body: dict, who: object, reader: object) -> dict:
    """A transformer of authors: refuses a description ``refuse``, else derives the label from it."""
    if body["description"] == "refuse":
        raise InvalidBody("refused by the transformer")
    return {"label": f"derived {body['description']}"}


def transformed_world(documents: Documents, rule: WriteTransformer) -> World:
    def undecodable(*args: object) -> None:
        raise AssertionError("a create decodes no stored book")

    transformers = WriteTransformers(
        load_schema(TOY_SCHEMA),
        {"Author": [rule]},
        TOY_SCHEMA.parent,
        decode=undecodable,  # type: ignore[arg-type]
        written=["Author"],
        tenant_root="Library",
    )
    return World(documents, transformers)


def author(description: str) -> PlannedWrite:
    return PlannedWrite(
        planned_method=WriteMethod.POST,
        planned_rp_path="authors",
        planned_body=json.dumps({"description": description}),
    )


@pytest.mark.spec("rp-service-api", "A consumer derives slots on the generic writes", "in a batch")
async def test_two_creates_in_a_batch_are_each_derived(documents: Documents) -> None:
    world = transformed_world(documents, label_from_description)
    await world.open()

    done = await world.write_all([author("one"), author("two")])

    assert world.session is not None
    stored = [
        {str(o) for o in (await world.session.get_graph(str(w.planned_iri)))[0].objects()}
        for w in done
    ]
    assert "derived one" in stored[0], "the first create is derived"
    assert "derived two" in stored[1], "the second create is derived"


@pytest.mark.spec(
    "rp-service-api", "A consumer derives slots on the generic writes", confidence="medium"
)
async def test_a_transformer_refusal_in_the_second_write_names_it_and_stores_nothing(
    documents: Documents,
) -> None:
    world = transformed_world(documents, label_from_description)
    await world.open()
    before = await world.snapshot()

    with pytest.raises(InvalidBody, match="refused by the transformer"):
        await world.write_all([author("one"), author("refuse")])

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == 1, "the refusal names the second write (Operation-Index: 1)"


# -- the "" fallbacks of a write that lacks a field (T8, DEC-6, RISK-3) --


def without(write: PlannedWrite, field: str) -> PlannedWrite:
    """``write`` with one planned field left out; a body naming the IRI drops its ``id`` too, so the
    missing IRI is what the write is refused for, not a body that names another."""
    left = write.model_copy(update={field: None})
    if field == "planned_iri" and left.planned_body:
        body = {k: v for k, v in json.loads(left.planned_body).items() if k != "id"}
        left = left.model_copy(update={"planned_body": json.dumps(body)})
    return left


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", confidence="medium"
)
@pytest.mark.parametrize(
    ("method", "field", "refusal"),
    [
        (WriteMethod.PUT, "planned_version", Conflict),
        (WriteMethod.DELETE, "planned_version", Conflict),
        (WriteMethod.PUT, "planned_iri", InvalidIri),
        (WriteMethod.DELETE, "planned_iri", InvalidIri),
        (WriteMethod.PUT, "planned_body", InvalidBody),
        (WriteMethod.POST, "planned_body", InvalidBody),
    ],
    ids=[
        "PUT without a version",
        "DELETE without a version",
        "PUT without an IRI",
        "DELETE without an IRI",
        "PUT without a body",
        "POST without a body",
    ],
)
async def test_a_write_lacking_a_field_is_refused_and_stores_nothing(
    documents: Documents, method: WriteMethod, field: str, refusal: type[Exception]
) -> None:
    world = World(documents)
    await world.open()
    iri, version = await world.seed("authors", "A")
    before = await world.snapshot()
    complete = {
        WriteMethod.PUT: replace("authors", iri, version, "A2"),
        WriteMethod.DELETE: delete("authors", iri, version),
        WriteMethod.POST: create("authors", "New"),
    }[method]

    with pytest.raises(refusal):
        await world.write_all([without(complete, field)])

    assert same(before, await world.snapshot()), "nothing was stored"
