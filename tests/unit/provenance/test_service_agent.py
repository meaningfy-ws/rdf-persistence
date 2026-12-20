"""The service agent in the activity (mcp-surface D-9, task 3.1): who carried it out, and for whom."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from rdflib import RDF, Graph, URIRef
from rdflib.namespace import PROV

from rdf_persistence import CallerAccess, TenantState, generated_models
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    PolicyDocument,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.services.file_write import FileWrite
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.discussion import dependent_records
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import open_session
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity, Replace
from rdf_persistence.provenance.services.provenance import activity_triples, completed
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.tenancy_world import book, make_world
from tests.toy import (
    ADA,
    BOB,
    MODULES,
    SETTINGS,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    caller,
    dune,
    held,
    role,
    toy_mapper,
)
from tests.unit.activity_helpers import activities, only_activity

REQUIREMENT = "A commit made through a service agent names the agent"
pytestmark = pytest.mark.spec("rp-messages", REQUIREMENT)

RP = "https://meaningfy.ws/ns/rdf-persistence#"
AGENT = "https://example.org/agents/assistant"
ACT = "urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a10"
ACT2 = "urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a11"
STARTED = datetime(2026, 11, 14, 10, 0, tzinfo=UTC)
TYPES = [URIRef(f"{RP}Replace"), PROV.Activity]
SERVICE_AGENT = URIRef(f"{RP}serviceAgent")
B1 = book_iri(1)
POLICY = AccessPolicy.from_document(
    PolicyDocument(
        roles=[
            RoleDefinition(
                role="editor",
                level=RoleLevel.TENANT,
                actions=[Action.READ, Action.MODIFY, Action.ANNOTATE],
            )
        ],
        agents=[AgentCeiling(agent=AGENT, actions=[Action.MODIFY, Action.ANNOTATE])],
    )
)


def built(*, agent: str | None = None, who: str = ADA) -> Activity:
    return completed(
        [],
        served=None,
        principal=Principal(id=who),
        started=STARTED,
        ended=STARTED + timedelta(seconds=1),
        activity_id=ACT,
        **({"agent": agent} if agent else {}),
    )[0]


def triples(model: Activity, **keywords) -> Graph:
    graph = Graph()
    for triple in activity_triples(model, TYPES, **keywords):
        graph.add(triple)
    return graph


def delegations(graph: Graph, agent: str = AGENT) -> list:
    return list(graph.objects(URIRef(agent), PROV.qualifiedDelegation))


def test_tc_3_1_1_completed_names_the_agent_beside_the_principal():
    activity = built(agent=AGENT)
    assert activity.was_associated_with == [ADA, AGENT], "the user, then the agent"
    assert activity.service_agent == AGENT, "the agent is named on its own slot"


def test_tc_3_1_3_completed_without_an_agent_is_as_before():
    activity = built()
    assert activity.was_associated_with == [ADA], "the user alone"
    assert activity.service_agent is None, "no service agent"
    assert delegations(triples(activity, principal=ADA)) == [], "no delegation triple"


def test_tc_3_1_2_the_agent_acts_on_behalf_of_the_principal_for_this_activity():
    graph = triples(built(agent=AGENT), principal=ADA)
    act, agent, user = URIRef(ACT), URIRef(AGENT), URIRef(ADA)
    assert (act, PROV.wasAssociatedWith, agent) in graph, "the agent is associated"
    assert (act, SERVICE_AGENT, agent) in graph, "the agent is the service agent"
    assert (agent, PROV.actedOnBehalfOf, user) in graph, "the shortcut"
    (node,) = delegations(graph)
    assert (node, RDF.type, PROV.Delegation) in graph, "the qualified form is a Delegation"
    assert (node, PROV.agent, user) in graph, "it names the user"
    assert (node, PROV.hadActivity, act) in graph, "it names the activity"


def test_tc_3_1_6_each_delegation_names_its_own_activity_and_user():
    graph = Graph()
    for activity_id, who in ((ACT, ADA), (ACT2, BOB)):
        model = built(agent=AGENT, who=who).model_copy(update={"id": activity_id})
        graph += triples(model, principal=who)
    named = {
        (str(graph.value(node, PROV.hadActivity)), str(graph.value(node, PROV.agent)))
        for node in delegations(graph)
    }
    assert named == {(ACT, ADA), (ACT2, BOB)}, "one delegation per activity, each for its user"


@pytest.mark.parametrize(
    "principal", [None, BOB], ids=["a service agent and no principal", "a principal not associated"]
)
def test_tc_3_1_7_an_agent_without_a_matching_principal_is_refused(principal):
    with pytest.raises(ValueError, match=ACT):
        triples(built(agent=AGENT), principal=principal)


def guarded_session(store: FakeStore, *, agent: str | None):
    access = held(role("editor", who=ADA))
    who = caller(principal=ADA).model_copy(update={"agent": agent})
    return (
        open_session(
            store,
            database=FAKE_DATABASE,
            tenant_iri=TENANT,
            principal=Principal(id=ADA),
            listings=Listings(load_schema(TOY_SCHEMA)),
            guards=WriteGuards(
                toy_mapper(), generated_models(*MODULES), Listings(load_schema(TOY_SCHEMA))
            ),
            dependent_records=dependent_records(load_schema(TOY_SCHEMA)),
            guard=CallerGuard(POLICY, who, access),
            clock=lambda: STARTED,
        ),
        who,
        access,
    )


@pytest.fixture
async def store() -> FakeStore:
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    async with open_session(
        fake,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        listings=Listings(load_schema(TOY_SCHEMA)),
    ) as system:
        await system.add_graph(B1, toy_mapper().to_triples(dune(B1, chapters=1)))
    return fake


@pytest.mark.spec("rp-messages", REQUIREMENT, "an assistant replaces a book")
async def test_tc_3_1_4_a_checked_session_replaces_a_book_under_its_callers_agent(store):
    opened, _, _ = guarded_session(store, agent=AGENT)
    async with opened as session:
        _, _, version = await session.get_graph(B1)
        await session.replace_graph(B1, toy_mapper().to_triples(dune(B1, chapters=2)), version)
    replaced = [a for a in await activities(store) if isinstance(a, Replace)]
    assert [a.service_agent for a in replaced] == [AGENT], "the stored Replace names the agent"


@pytest.mark.spec("rp-messages", REQUIREMENT, "a user's own replace")
async def test_tc_3_1_5_an_unguarded_session_records_no_agent(store):
    activity = await only_activity(store)
    assert activity.service_agent is None, "a system session names no agent"


async def test_tc_3_1_9_a_comment_under_an_agent_records_the_agent(store):
    opened, who, access = guarded_session(store, agent=AGENT)
    async with opened as session:
        collaboration = Collaboration(
            session,
            view=load_schema(TOY_SCHEMA),
            policy=POLICY,
            iris=DEFAULT_IRIS,
            mapper=toy_mapper(),
            models=generated_models(*MODULES),
            listings=Listings(load_schema(TOY_SCHEMA)),
            caller=who,
            access=access,
        )
        await collaboration.comment(B1, "hello")
    named = [a.service_agent for a in await activities(store) if a.service_agent]
    assert named == [AGENT], "the post, and not the seeding Add, names the agent"


async def test_tc_3_1_9_an_upload_under_an_agent_records_the_agent():
    world = await make_world(DEFAULT_IRIS, SETTINGS)
    who = caller(principal=ADA).model_copy(update={"agent": AGENT})
    access = CallerAccess(
        tenant=world.tenant,
        state=TenantState.ACTIVE,
        grants=[role("editor", target=world.tenant, who=ADA)],
    )
    guard = CallerGuard(POLICY, who, access)
    iri = book(world, 1)
    write = FileWrite(SimpleNamespace(), world.tenancy)  # type: ignore[arg-type]
    await write.add(
        world.tenant,
        Principal(id=ADA),
        iri,
        list(toy_mapper().to_triples(dune(iri, chapters=1))),
        [],
        guard=guard,
    )
    graph = URIRef(world.iris.provenance(world.tenant))
    uploaded = await activities(world.store, graph, world.database)
    named = [a.service_agent for a in uploaded if a.service_agent]
    assert named == [AGENT], "the upload's activity, and no other, names the agent"
