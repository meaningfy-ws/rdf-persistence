"""collections_of names no collection whose rule reads a protected slot (fine-grained-access D-4, F-1)."""

from pathlib import Path

import pytest

from rdf_persistence import generated_models
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.toy import (
    MODULES,
    TOY_SCHEMA,
    book_iri,
    caller,
    dune,
    held,
    poetry,
    role,
    shelf_iri,
    toy_mapper,
)
from tests.unit.collaboration.collaboration_data import a_shelf, collections_put
from tests.unit.persistence.dependent_helpers import opened

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
B1, S1 = book_iri(1), shelf_iri(1)
VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")
PROTECTED = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
OPEN = AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": []})).with_slot_rules(VIEW)


async def stored(store: FakeStore) -> None:
    """Book b1, published in 2020, and shelf s1 whose rule is ``published`` = 2020, stored with system reach.

    The rule is stored as if before ``published`` was protected: the write refusal never ran.
    """
    async with opened(store, None, listings=Listings(VIEW)) as session:
        await session.add_graph(B1, toy_mapper().to_triples(dune(B1, published="2020-01-01")))
        await collections_put(
            session, a_shelf(S1, membership_rule=poetry("published", "2020-01-01"))
        )


@pytest.mark.parametrize(
    ("policy", "who", "named"),
    [
        (PROTECTED, "reader", False),
        (PROTECTED, "librarian", True),
        (OPEN, "reader", True),
    ],
    ids=["reader, protected slot", "librarian", "no slot rule"],
)
async def test_a_collection_whose_rule_reads_a_protected_slot_is_not_named(
    store, policy, who, named
) -> None:
    """F-1: the holder of a rule on ``published`` would tell a reader the book's published value."""
    await stored(store)
    guard = CallerGuard(policy, caller(), held(role(who)))
    async with opened(store, None, listings=Listings(VIEW), guard=guard) as session:
        collaboration = Collaboration(
            session,
            view=VIEW,
            policy=policy,
            iris=DEFAULT_IRIS,
            mapper=toy_mapper(),
            models=generated_models(*MODULES),
            listings=Listings(VIEW),
            caller=caller(),
            access=held(role(who)),
        )
        found = await collaboration.collections_of(B1)
    assert (found.by_rule_iris == [S1]) is named, "the shelf is named as a holder by its rule"
    assert (found.member_iris == [S1]) is named, "the shelf is among the collections"
