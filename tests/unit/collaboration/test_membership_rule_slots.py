"""A membership rule may not use a protected slot (fine-grained-access D-4, DD-5): TC-1.4-8."""

from pathlib import Path

import pytest

from rdf_persistence import generated_models
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import MODULES, TOY_SCHEMA, caller, held, poetry, role, shelf_iri, toy_mapper
from tests.unit.collaboration.collaboration_data import a_shelf, collections_put
from tests.unit.persistence.dependent_helpers import opened

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
S1 = shelf_iri(1)
VIEW = load_schema(TOY_SCHEMA)
POLICY = AccessPolicy.from_document(
    load_policy(FIXTURES / "library.slots.policy.yaml")
).with_slot_rules(VIEW)


@pytest.mark.spec(
    "rp-access",
    "Protected slots are hidden from callers without access",
    "a membership rule on a protected slot",
)
@pytest.mark.parametrize(
    ("who", "slot", "value", "refused"),
    [
        ("librarian", "published", "2020-01-01", True),
        ("cataloguer", "published", "2020-01-01", True),
        ("librarian", "genre", "fiction", False),
    ],
    ids=["librarian", "cataloguer, who reads the slot", "an open slot"],
)
async def test_a_rule_naming_a_protected_slot_is_refused_for_every_writer(
    store, who, slot, value, refused
) -> None:
    """TC-1.4-8: whatever its roles, a writer may not make a rule on a slot some caller may not read."""
    listings = Listings(VIEW)
    guards = WriteGuards(toy_mapper(), generated_models(*MODULES), listings)
    guard = CallerGuard(POLICY, caller(), held(role(who)))
    async with opened(store, None, listings=listings, guards=guards, guard=guard) as session:
        if refused:
            with pytest.raises(InvalidBody) as raised:
                await collections_put(session, a_shelf(S1, membership_rule=poetry(slot, value)))
            assert str(raised.value) == "a membership rule may not use a protected slot", (
                "the refusal names no value"
            )
        else:
            await collections_put(session, a_shelf(S1, membership_rule=poetry(slot, value)))
            assert await session.heads([S1]), "the shelf is stored"
