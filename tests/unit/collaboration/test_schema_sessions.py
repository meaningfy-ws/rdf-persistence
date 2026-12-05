"""The schema-driven session (safe-defaults-and-green-nightly D-2; rp-aggregate-store, DEC-4, DEC-5).

``schema_invariants`` derives a session's keys, removal refusal, dependent records and dependence from
the schema; ``open_schema_session`` opens ``open_session`` with them. Toy schema, the fake store.
"""

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.collaboration.services.schema_sessions import (
    SessionInvariants,
    open_schema_session,
    schema_invariants,
)
from rdf_persistence.core.domain.exceptions import InUse, KeyConflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import AUTHOR, TENANT, TOY_SCHEMA, WRITTEN_BY, author_iri, book_iri
from tests.unit.activity_helpers import BOOK, isbn_book

pytestmark = pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    "an invariant switched off by name",
)

A1, B1, B2 = author_iri(1), book_iri(1), book_iri(2)
WHO = Principal(id="https://example.org/people/ada")
VIEW = load_schema(TOY_SCHEMA)
PARTIAL = load_schema(TOY_SCHEMA.parent / "partial.yaml")


def opened(store: FakeStore, **changes):
    return open_schema_session(
        store, VIEW, database=FAKE_DATABASE, tenant_iri=TENANT, principal=WHO, **changes
    )


async def fresh() -> FakeStore:
    """A fake store holding the one empty dataset the sessions open."""
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    return store


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    "a duplicate key is refused",
)
async def test_a_duplicate_key_is_refused():
    async with opened(await fresh()) as session:
        await session.add_graph(B1, isbn_book(B1, "1"))
        with pytest.raises(KeyConflict):
            await session.add_graph(B2, isbn_book(B2, "1"))


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    "a referenced removal is refused",
)
async def test_a_referenced_removal_is_refused():
    async with opened(await fresh()) as session:
        version = await session.add_graph(A1, [(URIRef(A1), RDF.type, AUTHOR)])
        await session.add_graph(
            B1, [(URIRef(B1), RDF.type, BOOK), (URIRef(B1), WRITTEN_BY, URIRef(A1))]
        )
        with pytest.raises(InUse):
            await session.remove(A1, version)


async def test_an_invariant_switched_off_by_name_is_not_enforced():
    async with opened(await fresh(), without=frozenset({"keys"})) as session:
        await session.add_graph(B1, isbn_book(B1, "1"))
        await session.add_graph(B2, isbn_book(B2, "1"))  # no KeyConflict


@pytest.mark.parametrize("name", ["keys", "removals", "dependent_records", "dependence"])
def test_a_name_in_without_gives_that_fields_empty_default(name):
    full, off = schema_invariants(VIEW), schema_invariants(VIEW, without=frozenset({name}))
    empty = SessionInvariants(keys=(), removals=None, dependent_records=(), dependence=())
    assert getattr(off, name) == getattr(empty, name), f"{name} is empty"
    others = {n for n in ("keys", "dependent_records", "dependence") if n != name}
    assert all(getattr(off, n) == getattr(full, n) for n in others), "the others are unchanged"
    assert full.keys, "the toy has keys"
    assert full.removals is not None, "the toy has a removal refusal"
    assert full.dependence, "the toy has dependence"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    "an unknown name",
)
def test_an_unknown_name_raises_naming_it():
    with pytest.raises(ValueError, match="nonsense"):
        schema_invariants(VIEW, without=frozenset({"nonsense"}))


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    "an unknown name",
)
async def test_an_unknown_name_opens_no_session():
    with pytest.raises(ValueError, match="nonsense"):
        async with opened(FakeStore(), without=frozenset({"nonsense"})):
            pytest.fail("a session was opened")


@pytest.mark.spec(
    "rp-aggregate-store", "A session opened from the schema enforces the schema's invariants"
)
def test_a_schema_without_the_discussion_module_has_no_dependent_records():
    assert schema_invariants(PARTIAL).dependent_records == (), "empty, no error"
    assert schema_invariants(VIEW).dependent_records, "the toy has the discussion"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session opened from the schema enforces the schema's invariants",
    confidence="medium",
)
def test_limits_none_gives_the_default_limits():
    assert schema_invariants(VIEW, None).removals is not None, "limits=None is accepted"
