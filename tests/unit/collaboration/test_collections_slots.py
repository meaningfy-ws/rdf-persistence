"""A collection is decoded from the stored graph, not the caller's view (fine-grained-access DD-3).

The decode is internal: it finds the members and how collections nest. A slot rule on ``has_part`` hides the
named members from a caller's own read of the shelf, not from the walk that finds which of them the caller may
read.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from rdf_persistence.access.domain.generated.rp_access import SlotRule
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import ADA, TENANT, TOY_SCHEMA, book_iri, caller, held, role, shelf_iri
from tests.unit.collaboration.collaboration_data import a_shelf, collections_put, put_book

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(
    Path(__file__).parents[2] / "fixtures" / "library" / "library.slots.policy.yaml"
)
S1, B1 = shelf_iri(1), book_iri(1)


def policy_of(readers: str | None) -> AccessPolicy:
    """A policy that lets only the role ``readers`` read and modify ``Shelf.has_part``; none: no rule."""
    rules = (
        []
        if readers is None
        else [
            SlotRule(
                class_name="Shelf",
                slot_name="has_part",
                reader_roles=[readers],
                modifier_roles=[readers],
            )
        ]
    )
    return AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": rules})).with_slot_rules(
        VIEW
    )


def session_of(store: FakeStore, guard: CallerGuard | None) -> Session:
    return Session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
        iris=DEFAULT_IRIS,
        listings=Listings(VIEW),
        guard=guard,
    )


async def seeded() -> FakeStore:
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    system = session_of(store, None)
    await put_book(system, B1)
    await collections_put(system, a_shelf(S1, has_part=[B1]))
    return store


@pytest.mark.parametrize(
    ("readers", "listed"),
    [
        pytest.param("cataloguer", None, id="librarian-may-not-read-has-part"),
        pytest.param("librarian", [B1], id="librarian-reads-has-part"),
        pytest.param(None, [B1], id="no-slot-rule"),
    ],
)
async def test_members_shows_the_named_members_only_to_a_reader_of_has_part(
    collaboration, readers: str | None, listed: list[str] | None
) -> None:
    """``members`` is a read path: the shelf's members are its ``has_part`` values (D-4)."""
    store = await seeded()
    guard = CallerGuard(policy_of(readers), caller(), held(role("librarian")))

    found = await collaboration(
        caller(), held(role("librarian")), session_of(store, guard)
    ).members(S1)

    assert found.member_iris == listed, "the members the caller may see of the shelf"


async def test_a_cascade_reaches_every_member_though_the_caller_may_not_read_has_part(
    collaboration,
) -> None:
    """``delete_cascade`` is a write: it reads the stored collection, or it would leave the members behind."""
    store = await seeded()
    system = session_of(store, None)
    version = (await system.get_graph(S1))[2]
    guard = CallerGuard(policy_of("cataloguer"), caller(), held(role("librarian")))

    await collaboration(caller(), held(role("librarian")), session_of(store, guard)).delete_cascade(
        S1, version
    )

    assert await system.heads([S1, B1]) == [], "the shelf and its member are both gone"
