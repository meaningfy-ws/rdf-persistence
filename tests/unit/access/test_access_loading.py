"""Loading one caller's access to one tenant: one query, the caller's rules only (PD-9, PD-10)."""

import pytest
from rdflib import Literal, URIRef

from rdf_persistence import Action, Principal, TenantState
from rdf_persistence.access.services.caller_access import load_caller_access
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.iris.domain.layout import graph_iri, system_database_name
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore
from tests.schema_helpers import TENANT_STATE_IRIS
from tests.toy import (
    ADA,
    BOB,
    SETTINGS,
    TENANT,
    access,
    ban,
    book_iri,
    direct,
    graph_of,
    role,
    toy_mapper,
)

pytestmark = pytest.mark.spec(
    "rp-access", "Tenants without a grant stay hidden", confidence="medium"
)

SYSTEM = system_database_name(SETTINGS.prefix)
BOOK_GRAPH = graph_of(book_iri(1))
RECORD_GRAPH = graph_iri(str(DEFAULT_IRIS.access(TENANT)))


@pytest.fixture
async def store() -> FakeStore:
    made = FakeStore()
    await made.create_dataset(SYSTEM)
    return made


async def keep(store: FakeStore, record) -> None:
    async with open_session(
        store, database=SYSTEM, tenant_iri=TENANT, principal=Principal(id=ADA)
    ) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(record)
        await work.commit()


RULES = {
    "role": role("reader"),
    "action": direct(Action.MODIFY, BOOK_GRAPH),
    "another": role("librarian", who=BOB),
}
BAN = ban(Action.MODIFY, BOOK_GRAPH)
BOBS_BAN = ban(Action.READ, who=BOB)


@pytest.mark.spec(
    "rp-access", "Access is decided per tenant and per aggregate", confidence="medium"
)
async def test_the_callers_grants_and_prohibitions_come_back_and_nobody_elses(store):
    await keep(
        store,
        access(
            grants=[RULES["role"], RULES["action"], RULES["another"]],
            prohibitions=[BAN, BOBS_BAN],
        ),
    )
    loaded = await load_caller_access(store, SYSTEM, TENANT, ADA)
    assert (loaded.tenant, loaded.state) == (TENANT, TenantState.ACTIVE), "the tenant and its state"
    assert sorted(loaded.grants or [], key=repr) == sorted(
        [RULES["role"], RULES["action"]], key=repr
    ), "a role grant and a direct grant, both of ADA"
    assert loaded.prohibitions == [BAN], "ADA's prohibition only"


async def test_a_caller_with_no_rules_still_gets_the_tenants_state(store):
    record = access(grants=[RULES["another"]])
    record.state = TenantState.DELETING
    await keep(store, record)
    loaded = await load_caller_access(store, SYSTEM, TENANT, ADA)
    assert loaded.state == TenantState.DELETING, "the state"
    assert (loaded.grants, loaded.prohibitions) == (None, None), "no rules"


@pytest.mark.spec("rp-access", "Tenants without a grant stay hidden")
async def test_a_tenant_without_an_access_record_is_not_found(store):
    with pytest.raises(NotFound, match="no access record"):
        await load_caller_access(store, SYSTEM, TENANT, ADA)


@pytest.mark.spec("rp-access", confidence="medium")
async def test_the_load_is_one_query_against_the_access_graph_of_the_tenant(store):
    await keep(store, access(grants=[RULES["role"]], prohibitions=[BAN]))
    before = len(store.sent("query"))
    await load_caller_access(store, SYSTEM, TENANT, ADA)
    sent = store.sent("query")[before:]
    assert len(sent) == 1, "one query"
    assert str(DEFAULT_IRIS.access(TENANT)) in sent[0], "it names the tenant's access record"


@pytest.mark.spec("rp-access", confidence="medium")
async def test_an_iri_that_would_break_the_query_is_refused_before_it_is_sent(store):
    with pytest.raises(ValueError, match="IRI"):
        await load_caller_access(store, SYSTEM, TENANT, "https://example.org/a> } DROP ALL {")
    assert store.sent("query") == [], "nothing was sent"


async def corrupt(store: FakeStore, predicate: URIRef, *values: URIRef | Literal) -> None:
    """Replace what the stored access record says through ``predicate`` with ``values``."""
    graph = toy_mapper().to_graph(access(grants=[RULES["action"]], prohibitions=[BAN]))
    record = URIRef(str(DEFAULT_IRIS.access(TENANT)))
    graph.remove((record, predicate, None))
    for value in values:
        graph.add((record, predicate, value))
    await store.put_graph(SYSTEM, RECORD_GRAPH, graph)


STATE_IRIS = TENANT_STATE_IRIS


# Class: a record with no usable state; an unknown one, and a count other than one (two stands for none too).
@pytest.mark.parametrize(
    "states",
    [
        (URIRef("https://example.org/not-a-state"),),
        (STATE_IRIS[TenantState.ACTIVE], STATE_IRIS[TenantState.DELETING]),
    ],
    ids=["unknown-state", "two-states"],
)
async def test_a_record_with_an_unusable_state_is_not_found_and_never_a_key_error(store, states):
    await corrupt(store, v.STATE, *states)
    with pytest.raises(NotFound, match=TENANT):
        await load_caller_access(store, SYSTEM, TENANT, ADA)


async def test_a_rule_with_an_unknown_action_is_not_found_and_never_a_key_error(store):
    graph = toy_mapper().to_graph(access(grants=[RULES["action"]]))
    for rule in graph.objects(None, v.GRANTS):
        graph.set(
            (rule, URIRef("http://www.w3.org/ns/odrl/2/action"), URIRef("https://example.org/fly"))
        )
    await store.put_graph(SYSTEM, RECORD_GRAPH, graph)
    with pytest.raises(NotFound, match=TENANT):
        await load_caller_access(store, SYSTEM, TENANT, ADA)
