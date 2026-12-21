"""Collaboration.history: the activities that touched one aggregate, as the schema's classes (model-extension D-6, D-20).

The toy library has the roles ``librarian`` and ``reader``; this file adds ``commenter``. Ada is a
librarian, bob a reader. Each commit starts a minute after the last, so the order by start time is
the order of the writes.
"""

import logging
from datetime import timedelta

import pytest
from rdflib import RDF, Graph, URIRef
from rdflib.namespace import PROV

from rdf_persistence import generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.aggregate_activities import activity_decoder
from rdf_persistence.core.domain.exceptions import InvalidBody, NotFound
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity, Add, Replace
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import ADA, BOB, MODULES, ROLES, ApproveBook, ShelveBooks, dune, role, toy_mapper
from tests.unit.collaboration.collaboration_data import (
    B1,
    B2,
    PROVENANCE,
    VIEW,
    collab,
    put,
    version,
)

pytestmark = pytest.mark.spec("rp-service-api", "An aggregate's history is served in PROV-O")

UNKNOWN = URIRef("https://example.org/ns/library#NoSuchClass")


@pytest.fixture(scope="module")
def rules(tmp_path_factory: pytest.TempPathFactory) -> AccessRules:
    path = tmp_path_factory.mktemp("roles") / "roles.yaml"
    path.write_text(
        ROLES.read_text() + "- {role: commenter, level: tenant, actions: [read, annotate]}\n"
    )
    return AccessRules(load_role_definitions(path))


def triples(iri: str):
    return toy_mapper().to_triples(dune(iri, chapters=1))


async def replace(session: Session, now: dict, iri: str = B1, **kwargs) -> None:
    """``iri`` replaced by itself a minute after the last commit."""
    now["t"] += timedelta(minutes=1)
    await session.replace_graph(iri, triples(iri), await version(session, iri), **kwargs)


async def commits(session: Session, now: dict, replaces: int) -> None:
    """B1 added, then replaced ``replaces`` times."""
    await put(session, dune(B1, chapters=1))
    for _ in range(replaces):
        await replace(session, now)


async def update(store: FakeStore, text: str) -> None:
    await store.update(FAKE_DATABASE, text)


async def test_history_lists_add_then_replaces_oldest_first_with_the_agent(session, ada, now):
    # TC-2.2-1
    await commits(session, now, 2)
    history = await ada.history(B1)
    assert [type(a) for a in history.history_activities] == [Add, Replace, Replace], "oldest first"
    assert all(a.was_associated_with == [ADA] for a in history.history_activities), "who did it"
    assert history.history_next_offset is None, "the page was not filled"


async def test_a_filled_page_names_its_next_offset_even_when_an_activity_is_left_out(
    session, ada, now, store, caplog
):
    # TC-2.2-1b and TC-2.2-7: a generation without its required at_time is refused by its class
    await commits(session, now, 4)
    page = await ada.history(B1, limit=2, offset=0)
    assert len(page.history_activities) == 2, "two of five"
    assert page.history_next_offset == 2, "the next page starts at 2"
    broken = page.history_activities[0].id
    await update(
        store,
        f"DELETE {{ GRAPH <{PROVENANCE}> {{ ?g <{v.AT_TIME}> ?t }} }} "
        f"WHERE {{ GRAPH <{PROVENANCE}> {{ <{broken}> <{v.HAS_GENERATION}> ?g . ?g <{v.AT_TIME}> ?t }} }}",
    )
    with caplog.at_level(logging.WARNING):
        page = await ada.history(B1, limit=2, offset=0)
    assert broken not in [a.id for a in page.history_activities], "the refused activity is skipped"
    assert len(page.history_activities) == 1, "the page holds one item"
    assert page.history_next_offset == 2, "and still names the next page"
    named = [r for r in caplog.records if r.__dict__.get("rp.activity.id") == broken]
    assert len(named) == 1, "one warning names it"
    assert named[0].__dict__.get("rp.resource") == B1, "and the aggregate"


async def test_each_activity_is_read_as_its_own_class_with_its_own_slots(session, ada, now):
    # TC-2.2-2
    await put(session, dune(B1, chapters=1))
    served = toy_mapper().served(
        ShelveBooks(id=new_activity_id(), used_resource=B1, shelf_note="top")
    )
    await replace(session, now, served=served)
    await replace(
        session,
        now,
        served=toy_mapper().served(ApproveBook(id=new_activity_id(), used_resource=B1)),
    )
    found = (await ada.history(B1)).history_activities
    assert [type(a) for a in found] == [Add, ShelveBooks, ApproveBook], "each in its own class"
    assert found[1].shelf_note == "top", "a slot Activity lacks survives"


async def test_a_shared_commit_holds_only_the_generation_of_the_aggregate(session, ada, now):
    # TC-2.2-3
    for iri in (B1, B2):
        await put(session, dune(iri, chapters=1))
    versions = {iri: await version(session, iri) for iri in (B1, B2)}
    now["t"] += timedelta(minutes=1)
    async with session.transaction() as transaction:
        for iri in (B1, B2):
            await transaction.replace_graph(iri, triples(iri), versions[iri])
    shared = (await ada.history(B1)).history_activities[-1]
    assert [g.entity for g in shared.generations] == [B1], "B2's generation is left out"


async def test_a_caller_who_cannot_read_gets_the_refusal_of_the_other_reads(session, rules):
    # TC-2.2-4
    await put(session, dune(B1, chapters=1))
    with pytest.raises(NotFound):
        await collab(rules, session, BOB).history(B1)


async def test_an_iri_with_no_graph_is_not_found(ada):
    # TC-2.2-5
    with pytest.raises(NotFound):
        await ada.history(B1)


@pytest.mark.parametrize(
    ("limit", "offset", "refused"),
    [(0, 0, True), (201, 0, True), (1, -1, True), (1, 0, False), (200, 0, False)],
)
async def test_limit_and_offset_are_bounded(session, ada, limit, offset, refused):
    # TC-2.2-6
    await put(session, dune(B1, chapters=1))
    if refused:
        with pytest.raises(InvalidBody):
            await ada.history(B1, limit=limit, offset=offset)
    else:
        assert len((await ada.history(B1, limit=limit, offset=offset)).history_activities) == 1


@pytest.mark.parametrize("types", [(UNKNOWN, PROV.Activity), (UNKNOWN,)], ids=["with", "without"])
async def test_an_activity_of_a_class_the_schema_lacks_is_read_as_activity(
    session, ada, store, types
):
    # TC-2.2-8
    await put(session, dune(B1, chapters=1))
    stored = (await ada.history(B1)).history_activities[0].id
    typed = " , ".join(f"<{t}>" for t in types)
    await update(
        store,
        f"DELETE {{ GRAPH <{PROVENANCE}> {{ <{stored}> a ?t }} }} "
        f"INSERT {{ GRAPH <{PROVENANCE}> {{ <{stored}> a {typed} }} }} "
        f"WHERE {{ GRAPH <{PROVENANCE}> {{ <{stored}> a ?t }} }}",
    )
    found = (await ada.history(B1)).history_activities
    assert [type(a) for a in found] == [Activity], "read as Activity itself"


class _Mapper:
    """A mapper that answers the class it is asked for, or raises ``error``."""

    def __init__(self, error: Exception | None) -> None:
        self.error = error

    def from_graph(self, cls, iri, graph, _none):
        if self.error:
            raise self.error
        return cls


@pytest.mark.parametrize(
    ("typed", "error", "read"),
    [(UNKNOWN, None, Activity), ("Add", None, Add), ("Add", KeyError("slot"), KeyError)],
    ids=["no class: Activity", "a class: its own", "mapper error: not hidden"],
)
def test_only_a_missing_class_falls_back_to_activity(typed, error, read):
    # review F4: a KeyError of the mapper is a LookupError too, but not a missing class
    view = VIEW
    iri = typed if isinstance(typed, URIRef) else URIRef(view.get_uri(typed, expand=True))
    graph = Graph()
    graph.add((URIRef(B1), RDF.type, iri))
    decode = activity_decoder(view, generated_models(*MODULES), _Mapper(error))
    if read is KeyError:
        with pytest.raises(KeyError):
            decode(B1, graph)
    else:
        assert decode(B1, graph) is read, "the class the types name, else Activity"


async def test_a_comment_is_not_in_the_history_of_its_aggregate(session, rules, now):
    # TC-2.1-5
    await put(session, dune(B1, chapters=1))
    writer = collab(rules, session, ADA, role("librarian"), role("commenter"))
    now["t"] += timedelta(minutes=1)
    await writer.comment(B1, "a remark")
    assert [type(a) for a in (await writer.history(B1)).history_activities] == [Add], "the add only"
