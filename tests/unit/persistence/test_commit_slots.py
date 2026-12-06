"""Commit-time checks read what is stored, whatever the caller may read (fine-grained-access D-4, F-2)."""

from pathlib import Path

import pytest
from rdflib import RDF, URIRef

from rdf_persistence import InUse
from rdf_persistence.access.domain.generated.rp_access import SlotRule
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_structure import dependence_links
from rdf_persistence.testkit import FakeStore
from tests.toy import TOY_SCHEMA, caller, held, role
from tests.unit.persistence.dependent_helpers import iri, opened
from tests.unit.persistence.referrer_helpers import StubRefusal

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

FIXTURES = Path(__file__).parents[2] / "fixtures" / "library"
LIB = "https://example.org/ns/library#"
AUDIT, RESULT, FINDING = (URIRef(LIB + n) for n in ("Audit", "AuditResult", "AuditFinding"))
OF_AUDIT, CITES_FINDING = URIRef(LIB + "ofAudit"), URIRef(LIB + "citesFinding")
A1, A2, R1, F1 = iri("audits", 1), iri("audits", 2), iri("results", 1), iri("findings", 1)
VIEW = load_schema(TOY_SCHEMA)
DOCUMENT = load_policy(FIXTURES / "library.slots.policy.yaml")


def policy_of(class_name: str, slot: str | None) -> AccessPolicy:
    """A policy that protects ``class_name.slot`` (a cataloguer reads and modifies it), or none."""
    rules = (
        []
        if slot is None
        else [
            SlotRule(
                class_name=class_name,
                slot_name=slot,
                reader_roles=["cataloguer"],
                modifier_roles=["cataloguer"],
            )
        ]
    )
    return AccessPolicy.from_document(DOCUMENT.model_copy(update={"slots": rules})).with_slot_rules(
        VIEW
    )


def as_librarian(store: FakeStore, policy: AccessPolicy, **options):
    """A session of a librarian, who may delete but not read the protected slot, over the toy schema's links."""
    guard = CallerGuard(policy, caller(), held(role("librarian")))
    return opened(
        store, None, links=dependence_links(VIEW), listings=Listings(VIEW), guard=guard, **options
    )


@pytest.mark.parametrize("slot", ["cites_finding", None], ids=["slot protected", "no slot rule"])
async def test_a_delete_is_refused_while_a_hidden_link_still_refers_to_the_root(
    store, slot
) -> None:
    """The refusal reads every referrer, though the caller may not read the link that makes it."""
    async with opened(store, None, links=(), listings=Listings(VIEW)) as system:
        f1 = await system.add_graph(F1, [(URIRef(F1), RDF.type, FINDING)])
        await system.add_graph(
            A1, [(URIRef(A1), RDF.type, AUDIT), (URIRef(A1), CITES_FINDING, URIRef(F1))]
        )
    async with as_librarian(
        store, policy_of("Audit", slot), removals=StubRefusal(frozenset({FINDING}))
    ) as session:
        shown = await session.referrer_rows(F1)
        with pytest.raises(InUse) as refused:
            await session.remove(F1, f1)
    assert refused.value.iris == (F1,), "the finding is named in use"
    assert (len(shown) == 1) is (slot is None), (
        "a surface read shows the row only if the slot is open"
    )


@pytest.mark.parametrize("slot", ["of_audit", None], ids=["pointer protected", "no slot rule"])
async def test_a_part_keeps_its_whole_though_the_pointer_is_hidden(store, slot) -> None:
    """A hidden pointer reads empty for the caller, but the stored one still binds the part to its whole."""
    async with opened(store, None, listings=Listings(VIEW)) as system:
        for audit in (A1, A2):
            await system.add_graph(audit, [(URIRef(audit), RDF.type, AUDIT)])
        r1 = await system.add_graph(
            R1, [(URIRef(R1), RDF.type, RESULT), (URIRef(R1), OF_AUDIT, URIRef(A1))]
        )
    async with as_librarian(store, policy_of("AuditResult", slot)) as session:
        with pytest.raises(Conflict, match="a part keeps its whole"):
            await session.replace_graph(
                R1, [(URIRef(R1), RDF.type, RESULT), (URIRef(R1), OF_AUDIT, URIRef(A2))], r1
            )
