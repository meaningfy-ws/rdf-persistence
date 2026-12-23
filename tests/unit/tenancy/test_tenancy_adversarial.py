"""The rename and the root label check (mwb2-adoption-fixes PD-3), attacked at their edges."""

import pytest
from pydantic import ValidationError
from rdflib import Literal, URIRef
from rdflib.namespace import RDF

from rdf_persistence.core.domain.exceptions import (
    Conflict,
    InvalidBody,
    NotFound,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.testkit import FakeFileStore, FakeStore
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.toy import ADA, BOB, SETTINGS, library_slots, toy_mapper, toy_rules

pytestmark = pytest.mark.spec("rp-tenancy", "A tenant has one label")

IRIS = Iris(SETTINGS)
CREATOR = Principal(id=ADA)
BEN = Principal(id=BOB)
OTHER = "https://example.org/other"


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
async def tenancy(store) -> Tenancy:
    made = Tenancy(
        store,
        FakeFileStore(),
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
    )
    await made.ensure_system_database()
    return made


async def _root_label(store, tenant: str) -> str:
    async with open_session(
        store,
        database=IRIS.resource_name(tenant),
        tenant_iri=tenant,
        principal=CREATOR,
    ) as session:
        return (await UnitOfWork(session, toy_mapper()).get(Library, tenant)).label


async def _both(tenancy, store, tenant: str) -> tuple[str, str]:
    return (await tenancy.records.get(tenant))[0].label, await _root_label(store, tenant)


@pytest.mark.spec("rp-tenancy", "A tenant has one label", confidence="medium")
async def test_renaming_an_unknown_tenant_is_not_found_and_writes_nothing(tenancy, store):
    writes = len(store.sent("update"))
    with pytest.raises(NotFound):
        await tenancy.rename(f"{SETTINGS.base}libraries/nope", "B", '"v"', BEN)
    assert len(store.sent("update")) == writes, "nothing was written for an unknown tenant"


async def test_a_root_write_that_conflicts_leaves_the_record_and_the_root_alone(tenancy, store):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    _, version = await tenancy.records.get(summary.id)
    before = await _both(tenancy, store, summary.id)
    store.on("update", Conflict("root moved"), times=1)  # the rename's first update: the root's
    with pytest.raises(Conflict):
        await tenancy.rename(summary.id, "B", version, BEN)
    assert await _both(tenancy, store, summary.id) == before, "neither side changed"
    assert (await tenancy.records.get(summary.id))[1] == version, "the record's version is unmoved"


@pytest.mark.spec("rp-tenancy", "A tenant has one label", confidence="medium")
async def test_a_rename_to_the_same_label_still_moves_the_record_version(tenancy, store):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    _, version = await tenancy.records.get(summary.id)
    new = await tenancy.rename(summary.id, "A", version, BEN)
    assert await _both(tenancy, store, summary.id) == ("A", "A"), (
        "a same-label rename leaves both sides as they were"
    )
    assert new != version, "a rename is a write of the record: the old version is spent"


@pytest.mark.spec("rp-tenancy", "A tenant has one label", confidence="medium")
async def test_two_renames_in_a_row_each_need_the_version_the_last_answered(tenancy, store):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    _, version = await tenancy.records.get(summary.id)
    second = await tenancy.rename(summary.id, "B", version, BEN)
    await tenancy.rename(summary.id, "C", second, BEN)
    assert await _both(tenancy, store, summary.id) == ("C", "C"), (
        "the last rename won on both sides"
    )
    with pytest.raises(Conflict):
        await tenancy.rename(summary.id, "D", second, BEN)
    assert await _both(tenancy, store, summary.id) == ("C", "C"), "the stale one changed nothing"


# Class: a blank label (the empty one stands for the spaces)
@pytest.mark.parametrize("label", [""])
async def test_an_invalid_label_is_refused_before_the_root_is_written(tenancy, store, label):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    _, version = await tenancy.records.get(summary.id)
    before = await _both(tenancy, store, summary.id)
    with pytest.raises(ValidationError):
        await tenancy.rename(summary.id, label, version, BEN)
    assert await _both(tenancy, store, summary.id) == before, (
        "a refused label is stored in neither the root nor the record (R1-1)"
    )


async def test_a_label_with_a_trailing_period_reaches_both_sides_verbatim(tenancy, store):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    _, version = await tenancy.records.get(summary.id)
    await tenancy.rename(summary.id, "Ghent.", version, BEN)
    assert await _both(tenancy, store, summary.id) == ("Ghent.", "Ghent."), (
        "the period is kept on both sides"
    )


# --- vet_root ---------------------------------------------------------------------------------


def _label(predicate_of_label: URIRef, tenant: str, *values: str, subject: str | None = None):
    return [(URIRef(subject or tenant), predicate_of_label, Literal(v)) for v in values]


@pytest.fixture
def label_predicate() -> URIRef:
    return vocabulary.predicate("label")


@pytest.mark.spec("rp-tenancy", "A tenant has one label", "the root cannot change the label")
async def test_vet_root_accepts_exactly_the_records_label(tenancy, label_predicate):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    await tenancy.vet_root(summary.id, _label(label_predicate, summary.id, "A"), CREATOR)


@pytest.mark.spec("rp-tenancy", "A tenant has one label", "the root cannot change the label")
@pytest.mark.parametrize(
    "labels", [(), ("A", "B"), ("B",), ("A", "A2")], ids=["none", "two", "other", "extra"]
)
async def test_vet_root_refuses_none_two_or_other_labels(tenancy, label_predicate, labels):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    with pytest.raises(InvalidBody, match="label route"):
        await tenancy.vet_root(summary.id, _label(label_predicate, summary.id, *labels), CREATOR)


async def test_vet_root_ignores_the_label_of_another_subject(tenancy, label_predicate):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    triples = [
        *_label(label_predicate, summary.id, "A"),
        *_label(label_predicate, summary.id, "Z", subject=OTHER),
    ]
    await tenancy.vet_root(summary.id, triples, CREATOR)


async def test_vet_root_does_not_take_another_subjects_label_for_the_roots(
    tenancy, label_predicate
):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    only_other = _label(label_predicate, summary.id, "A", subject=OTHER)
    with pytest.raises(InvalidBody):
        await tenancy.vet_root(summary.id, only_other, CREATOR)


@pytest.mark.spec("rp-tenancy", "A tenant has one label", confidence="medium")
async def test_vet_root_on_an_unknown_tenant_is_not_found(tenancy, label_predicate):
    with pytest.raises(NotFound):
        await tenancy.vet_root(f"{SETTINGS.base}libraries/nope", [], CREATOR)


@pytest.mark.spec("rp-service-api", "A language tag is never dropped")
async def test_vet_root_refuses_a_language_tag_on_a_label(tenancy, label_predicate):
    """langstring-support DEC-4: a tag on a slot that is not lang_string is refused, never dropped."""
    summary = await tenancy.create("A", library_slots(), CREATOR)
    tagged = [(URIRef(summary.id), label_predicate, Literal("A", lang="en"))]
    with pytest.raises(StoredDataInvalid, match="Library.label"):
        await tenancy.vet_root(summary.id, tagged, CREATOR)


async def test_a_type_triple_does_not_count_as_a_label(tenancy, label_predicate):
    summary = await tenancy.create("A", library_slots(), CREATOR)
    triples = [(URIRef(summary.id), RDF.type, URIRef(OTHER))]
    with pytest.raises(InvalidBody):
        await tenancy.vet_root(summary.id, triples, CREATOR)
