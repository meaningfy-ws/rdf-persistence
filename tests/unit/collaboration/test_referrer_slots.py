"""Referrers and root reads leave out protected slots (fine-grained-access D-4, DD-6): TC-1.4-5, TC-1.4-6."""

from pathlib import Path

import pytest
from rdflib import SKOS, Literal, URIRef

from rdf_persistence.access.domain.generated.rp_access import SlotRule
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.toy import (
    TOY_SCHEMA,
    WRITTEN_BY,
    author_iri,
    book_iri,
    caller,
    dune,
    held,
    role,
    toy_mapper,
)
from tests.unit.persistence.dependent_helpers import opened
from tests.unit.persistence.referrer_helpers import author

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
B1, A1 = book_iri(1), author_iri(1)
PUBLISHED = URIRef("http://purl.org/dc/terms/issued")
VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")


def policy_of(*slots: str) -> AccessPolicy:
    """A policy that protects the given slots of ``Book``: a cataloguer reads them, a librarian modifies them."""
    rules = [
        SlotRule(
            class_name="Book",
            slot_name=slot,
            reader_roles=["cataloguer"],
            modifier_roles=["librarian"],
        )
        for slot in slots
    ]
    return AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": rules})).with_slot_rules(
        VIEW
    )


async def stored(store: FakeStore) -> None:
    """Author a1 and book b1 written by a1, published and labelled, stored with system reach."""
    async with opened(store, None, listings=Listings(VIEW)) as session:
        await session.add_graph(A1, author(A1))
        await session.add_graph(
            B1, toy_mapper().to_triples(dune(B1, published="2020-01-01", written_by=A1))
        )


def session_of(store: FakeStore, policy: AccessPolicy, who: str):
    access = held(role(who))
    return opened(store, None, guard=CallerGuard(policy, caller(), access))


@pytest.mark.parametrize(
    ("protected", "who", "listed"),
    [
        (("written_by",), "reader", False),
        (("written_by",), "librarian", True),
        (("published",), "reader", True),
        ((), "reader", True),
    ],
    ids=["reader, hidden link", "librarian", "reader, other slot hidden", "no rules"],
)
async def test_a_referrer_through_a_hidden_slot_is_left_out(store, protected, who, listed) -> None:
    """TC-1.4-5: the row of a link a caller may not read is dropped before the referrer is named."""
    await stored(store)
    async with session_of(store, policy_of(*protected), who) as session:
        rows = await session.referrer_rows(A1)
    assert [(r.referrer, r.predicate) for r in rows] == (
        [(B1, str(WRITTEN_BY))] if listed else []
    ), "the referrers the caller is shown"


@pytest.mark.parametrize(
    ("protected", "who", "shown"),
    [
        (("label",), "reader", False),
        (("label",), "librarian", True),
        ((), "reader", True),
    ],
    ids=["reader, hidden label", "librarian", "no rules"],
)
async def test_a_label_in_a_hidden_slot_is_left_out(store, protected, who, shown) -> None:
    """TC-1.4-6: the referrer is listed with no label (``root_texts``), and ``root_values`` states no hidden value."""
    await stored(store)
    async with session_of(store, policy_of(*protected), who) as session:
        texts = await session.root_texts([B1], SKOS.prefLabel)
    assert texts == ({B1: "Dune"} if shown else {}), "the text of the label"


@pytest.mark.parametrize(
    ("protected", "who", "shown"),
    [(("published",), "reader", False), (("published",), "librarian", True), ((), "reader", True)],
    ids=["reader", "librarian", "no rules"],
)
async def test_a_hidden_value_of_the_root_is_left_out(store, protected, who, shown) -> None:
    """DD-6: ``root_values`` answers no value of a predicate the caller may not read."""
    await stored(store)
    async with session_of(store, policy_of(*protected), who) as session:
        values = await session.root_values(B1, [PUBLISHED])
    assert (len(values[PUBLISHED]) == 1) is shown, "the published value"
    assert not shown or Literal("2020-01-01") in {Literal(str(v)) for v in values[PUBLISHED]}, (
        "the value is the stored one"
    )
