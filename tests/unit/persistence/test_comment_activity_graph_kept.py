"""A comment of an extension class is placed as a comment, and a record outlives the book it names."""

from collections.abc import AsyncIterator

import pytest
from rdflib import URIRef

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from tests.toy import ADA, ROLES, dune, role
from tests.unit.activity_helpers import B1, PROVENANCE, stored_graph
from tests.unit.collaboration.collaboration_data import T0, collab, put, version
from tests.unit.collaboration.collaboration_data import opened as library_session

KEPT = "The record of a commit is kept across the provenance graph and the comment activity graph"
COMMENTS = comment_activities(PROVENANCE)
RULES = AccessRules(load_role_definitions(ROLES))


@pytest.fixture
async def ada(store: FakeStore) -> AsyncIterator[Collaboration]:
    """Ada, a librarian, on a tenant with the book ``B1``."""
    async with library_session(store, {"t": T0}, ADA, RULES) as session:
        await put(session, dune(B1, chapters=1))
        yield collab(RULES, session, ADA, role("librarian"))


@pytest.mark.spec("rp-messages", KEPT, "the class in the part decides")
async def test_the_record_of_a_comment_of_an_extension_class_is_kept_apart(store, ada):
    before = await stored_graph(store, PROVENANCE)

    comment = await ada.comment(B1, "x", fields={"severity": "major"})

    apart = await stored_graph(store, COMMENTS)
    [part] = apart.subjects(v.ENTITY, URIRef(comment))
    assert (part, v.ENTITY_CLASS, v.ANNOTATION) in apart, "the part names the comment class"
    assert set(await stored_graph(store, PROVENANCE)) == set(before), "and nothing else is stored"


@pytest.mark.spec("rp-messages", KEPT, "the comment activity graph is kept")
async def test_the_record_of_a_comment_stays_when_its_book_is_removed(store, ada):
    await ada.comment(B1, "x")
    record = set(await stored_graph(store, COMMENTS))
    assert (None, v.USED, URIRef(B1)) in await stored_graph(store, COMMENTS), "it names the book"

    await ada.session.remove(B1, await version(ada.session, B1))

    assert record <= set(await stored_graph(store, COMMENTS)), "the record stays where it was"
