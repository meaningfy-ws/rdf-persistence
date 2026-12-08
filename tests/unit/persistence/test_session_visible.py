"""The session's filtered read (fine-grained-access D-4, DD-2): ``get_graph`` is filtered, ``stored_graph`` is not."""

from pathlib import Path

import pytest
from rdflib import URIRef

from rdf_persistence import Action
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.toy import TOY_SCHEMA, ban, book_iri, caller, dune, graph_of, held, role, toy_mapper
from tests.unit.persistence.dependent_helpers import opened

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
B1 = book_iri(1)
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
VIEW = load_schema(TOY_SCHEMA)
POLICY = AccessPolicy.from_document(
    load_policy(FIXTURES / "library.slots.policy.yaml")
).with_slot_rules(VIEW)
READER = held(role("reader"))
LIBRARIAN = held(role("librarian"))


def session_of(store: FakeStore, guard: CallerGuard | None = None):
    return opened(store, listings=Listings(VIEW), guard=guard)


def guard_of(access) -> CallerGuard:
    return CallerGuard(POLICY, caller(), access)


async def stored(store: FakeStore) -> None:
    """b1, published, stored with system reach."""
    async with session_of(store) as session:
        await session.add_graph(B1, toy_mapper().to_triples(dune(B1, published="2020-01-01")))


def has_published(graph) -> bool:
    return bool(list(graph.triples((None, PUBLISHED, None))))


async def test_a_reader_is_not_shown_a_protected_slot_and_a_librarian_is(store: FakeStore) -> None:
    """TC-1.3-1, -3 through the session: the façade filters ``get_graph``."""
    await stored(store)
    seen = {}
    for name, access in (("reader", READER), ("librarian", LIBRARIAN)):
        async with session_of(store, guard_of(access)) as session:
            seen[name] = await session.get_graph(B1)
    assert not has_published(seen["reader"][0]), "the reader's graph has no published triple"
    assert has_published(seen["librarian"][0]), "the librarian's has it"


@pytest.mark.spec(
    "rp-access", "Accepted disclosures are stated", "the same version for every reader"
)
async def test_the_version_and_graph_iri_are_the_same_for_every_reader(store: FakeStore) -> None:
    """TC-1.3-7: DEC-12; the tracking triples stay in the filtered graph."""
    await stored(store)
    got = {}
    for name, access in (("reader", READER), ("librarian", LIBRARIAN)):
        async with session_of(store, guard_of(access)) as session:
            got[name] = await session.get_graph(B1)
    assert got["reader"][1:] == got["librarian"][1:], "the graph IRI and the version"
    tracked = {n: set(g.triples((i, None, None))) for n, (g, i, _) in got.items()}
    assert tracked["reader"], "the version is tracked"
    assert tracked["reader"] == tracked["librarian"], "the tracking statements"


async def test_an_unguarded_session_and_a_trusted_block_read_everything(store: FakeStore) -> None:
    """TC-1.3-5, -6: system reach, and a write rule's read in the reader's session, see ``published``."""
    await stored(store)
    async with session_of(store) as session:
        assert has_published((await session.get_graph(B1))[0]), "no guard: everything"
    reader = guard_of(READER)
    async with session_of(store, reader) as session:
        with reader.trusted("write-rule"):
            assert has_published((await session.get_graph(B1))[0]), "trusted: everything"


async def test_stored_graph_is_unfiltered_but_checks_the_aggregate(store: FakeStore) -> None:
    """DD-2: the toolkit's own read keeps ``published`` for a reader and still refuses a banned aggregate."""
    await stored(store)
    async with session_of(store, guard_of(READER)) as session:
        assert has_published((await session.stored_graph(B1))[0]), "the reader's stored graph"
    banned = guard_of(held(role("reader"), bans=[ban(Action.READ, graph_of(B1))]))
    async with session_of(store, banned) as session:
        with pytest.raises((NotFound, Forbidden)):
            await session.stored_graph(B1)
