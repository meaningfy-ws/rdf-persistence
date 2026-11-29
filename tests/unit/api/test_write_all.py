"""``Aggregates.write_all`` plans every write, then commits them as one transaction (PD-12, DEC-8)."""

import json
from datetime import UTC, datetime

import pytest
from rdflib import Dataset, Graph
from rdflib.compare import isomorphic

from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, NotFound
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
from rdf_persistence_generation.cli import main as generate
from tests.unit.api.iri_policy_helpers import TenancyDouble

TENANT = "https://example.org/tenants/t1"
ADA = Principal(id="https://example.org/people/ada")
PYPROJECT = """
[tool.rp-generate]
schema = "m.yaml"
package = "app.domain.generated"
migrations = "migrations"
"""
SCHEMA = """
id: https://example.org/ns/m
name: m
title: Module
version: "1"
description: A module for the tests.
prefixes:
  tst: https://example.org/ns/m#
  linkml: https://w3id.org/linkml/
default_prefix: tst
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
classes:
  Crate:
    title: Crate
    description: A root.
    mixins: [AggregateRoot, Described]
    annotations:
      rp_path: crates
  Box:
    title: Box
    description: Another root.
    mixins: [AggregateRoot, Described]
    annotations:
      rp_path: boxes
"""


@pytest.fixture(scope="module")
def documents(tmp_path_factory: pytest.TempPathFactory) -> Documents:
    project = tmp_path_factory.mktemp("crates")
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (project / "m.yaml").write_text(SCHEMA, encoding="utf-8")
    assert generate(["--project", str(project / "pyproject.toml")]) == 0, "rp-generate failed"
    return Documents(load_schema(project / "m.yaml"), project / "app" / "domain" / "generated")


class World:
    """A session on a fake store, the service over it, and the marks ``write_all`` made."""

    def __init__(self, documents: Documents) -> None:
        self.store = FakeStore()
        self.documents = documents
        self.session: Session | None = None
        self.aggregates = Aggregates(documents, TenancyDouble(lambda: self.session))  # type: ignore[arg-type]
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
        )
        return iri, version

    async def snapshot(self) -> dict[str, Graph]:
        """Every graph of the database, by name."""
        data = Dataset()
        data.parse(data=await self.store.export_quads(FAKE_DATABASE), format="nquads")
        return {str(g.identifier): Graph() + g for g in data.graphs()}

    async def write_all(self, writes: list[PlannedWrite]) -> list[PlannedWrite]:
        return await self.aggregates.write_all(
            TENANT, ADA, writes, at=self.marks.append, may_read=lambda iri: True, readable=None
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


def same(before: dict[str, Graph], after: dict[str, Graph]) -> bool:
    return before.keys() == after.keys() and all(isomorphic(before[n], after[n]) for n in before)


async def test_a_create_a_replace_and_a_delete_are_stored_in_one_commit(
    documents: Documents,
) -> None:
    world = World(documents)
    await world.open()
    kept, kept_version = await world.seed("crates", "A")
    gone, gone_version = await world.seed("boxes", "B")
    commits_before = len(world.store.sent("update"))

    done = await world.write_all(
        [
            create("crates", "New"),
            replace("crates", kept, kept_version, "A2"),
            delete("boxes", gone, gone_version),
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
    box, box_version = await world.seed("boxes", "B")
    before = await world.snapshot()

    with pytest.raises(NotFound):
        await world.write_all([create("crates", "New"), replace("crates", box, box_version, "X")])

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == 1, "the refusal names the second write"


async def test_an_invalid_body_in_the_second_write_names_its_index(documents: Documents) -> None:
    world = World(documents)
    await world.open()
    before = await world.snapshot()
    bad = PlannedWrite(
        planned_method=WriteMethod.POST,
        planned_rp_path="crates",
        planned_body=json.dumps({"nope": 1}),
    )

    with pytest.raises(InvalidBody):
        await world.write_all([create("crates", "New"), bad])

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == 1, "the refusal names the second write"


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
    first, first_version = await world.seed("crates", "A")
    second, second_version = await world.seed("boxes", "B")
    before = await world.snapshot()
    world.store.on("update", Conflict("lost", iris=(second if names_second else TENANT,)))

    with pytest.raises(Conflict):
        await world.write_all(
            [
                replace("crates", first, first_version, "A2"),
                replace("boxes", second, second_version, "B2"),
            ]
        )

    assert same(before, await world.snapshot()), "nothing was stored"
    assert world.marks[-1] == last, "the last mark is the conflicting write, or None"
