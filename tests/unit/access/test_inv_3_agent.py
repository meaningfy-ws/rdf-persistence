"""INV-3: a service agent is allowed an action only when its user is and the policy lists it (assurance-retrofit)."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from rdf_persistence import Action, generated_models
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    MODULES,
    TENANT,
    ban,
    book_iri,
    caller,
    direct,
    graph_of,
    held,
    role,
    toy_mapper,
    toy_rules,
)
from tests.unit.collaboration.assignees_world import (
    LIBRARIAN,
    NONE,
    ONE,
    P1,
    PRINCIPAL_OF,
    REVIEWER,
    RITA,
    TWO,
    B,
    access_for,
    assignees_of,
    in_review,
    reads,
    write_world,
)
from tests.unit.collaboration.collaboration_data import VIEW

pytestmark = pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")

RULES = toy_rules()
BOOK = book_iri(1)
LISTED = "https://example.org/agents/listed"
UNLISTED = "https://example.org/agents/unlisted"
ACTION = st.sampled_from(list(Action))
AGENT = st.sampled_from([None, LISTED, UNLISTED])
CEILING = st.sets(ACTION)
TARGETS = st.sampled_from([TENANT, graph_of(BOOK)])
GRANTS = st.lists(
    st.one_of(
        st.builds(role, st.sampled_from(["librarian", "reader"]), TARGETS),
        st.builds(direct, ACTION, TARGETS),
    ),
    max_size=3,
    unique_by=lambda g: (g.target, g.role, g.action),
)
GLOBAL_ROLES = st.lists(st.sampled_from(["admin", "app-editor", "stranger"]), max_size=2)
AS_LIBRARIAN = [role("librarian")]


def acting(agent: str | None, *global_roles: str):
    return caller(*global_roles).model_copy(update={"agent": agent})


def listed(agent: str | None, ceiling: set[Action], action: Action) -> bool:
    """The policy's rule, stated here: no agent, or a listed one whose ceiling holds the action."""
    if agent is None:
        return True
    return agent == LISTED and (action in ceiling or (action == Action.READ and bool(ceiling)))


@given(
    agent=AGENT,
    ceiling=CEILING,
    grants=GRANTS,
    target=st.sampled_from([TENANT, BOOK]),
    action=ACTION,
)
@example(UNLISTED, set(), AS_LIBRARIAN, BOOK, Action.MODIFY)
@example(LISTED, {Action.READ}, AS_LIBRARIAN, BOOK, Action.MODIFY)
def test_decide_passes_an_agent_only_when_listed(agent, ceiling, grants, target, action) -> None:
    policy = AccessPolicy(RULES, {LISTED: ceiling})
    access = held(*grants)
    try:
        policy.decide(acting(agent), access, target, action)
    except (Forbidden, NotFound):
        return
    assert listed(agent, ceiling, action)
    assert RULES.may(caller(), access, target, action)


@given(agent=AGENT, ceiling=CEILING, grants=GRANTS, action=ACTION)
@example(LISTED, {Action.READ}, AS_LIBRARIAN, Action.MODIFY)
def test_decide_verb_passes_an_agent_only_when_listed(agent, ceiling, grants, action) -> None:
    policy = AccessPolicy(RULES, {LISTED: ceiling})
    access = held(*grants)
    try:
        policy.decide_verb(acting(agent), access, BOOK, action)
    except (Forbidden, NotFound):
        return
    assert listed(agent, ceiling, action)
    assert RULES.may(caller(), access, BOOK, Action.READ)


@given(agent=AGENT, ceiling=CEILING, global_roles=GLOBAL_ROLES, action=ACTION)
@example(UNLISTED, set(), ["app-editor"], Action.MODIFY)
def test_decide_application_passes_an_agent_only_when_listed(
    agent, ceiling, global_roles, action
) -> None:
    policy = AccessPolicy(RULES, {LISTED: ceiling})
    try:
        policy.decide_application(acting(agent, *global_roles), action)
    except Forbidden:
        return
    assert listed(agent, ceiling, action)
    RULES.require_application(caller(*global_roles), action)  # the user may, or this raises


@given(
    agent=AGENT,
    ceiling=CEILING,
    global_roles=GLOBAL_ROLES,
    creator_roles=st.lists(st.sampled_from(["*", "admin"])),
)
@example(LISTED, {Action.READ}, [], ["*"])
def test_decide_tenant_creation_passes_an_agent_only_when_listed_to_modify(
    agent, ceiling, global_roles, creator_roles
) -> None:
    policy = AccessPolicy(RULES, {LISTED: ceiling})
    try:
        policy.decide_tenant_creation(acting(agent, *global_roles), creator_roles)
    except Forbidden:
        return
    assert listed(agent, ceiling, Action.MODIFY)
    RULES.require_tenant_creation(caller(*global_roles), creator_roles)


# -- Assigning, taking and dropping decide outside the policy's ``decide*``: no contract, a test (DEC-11) --


@pytest.fixture
def world(tmp_path):
    return write_world(tmp_path)


@pytest.fixture
async def open_session(world):
    """A session over a store of its own, with the guard of the assignable workflow."""
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    guards = WriteGuards(toy_mapper(), generated_models(*MODULES), Listings(VIEW), world.workflows)
    async with fake_session(store, tenant_iri=TENANT, guards=guards) as session:
        yield session


def collaborating(world, session, who: str, *, ceilings=None, agent=None, bans=None):
    """A ``Collaboration`` for ``who``, through ``agent`` under ``ceilings``, with ``bans``."""
    return Collaboration(
        session,
        view=VIEW,
        policy=AccessPolicy(world.rules, ceilings),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(VIEW),
        workflows=world.workflows,
        caller=caller(principal=PRINCIPAL_OF[who]).model_copy(update={"agent": agent}),
        access=access_for(who).model_copy(update={"prohibitions": bans}),
        access_of=reads,
    )


WITH_RITA = frozenset({P1, RITA})
# (who may do it, the assignees stored, the verb): each succeeds for the user alone
CHANGES = {
    "assign": (LIBRARIAN, NONE, lambda c, version: c.assign(B, sorted(TWO), if_version=version)),
    "take": (REVIEWER, ONE, lambda c, _: c.take(B)),
    "drop": (REVIEWER, WITH_RITA, lambda c, _: c.drop(B)),
}


@pytest.mark.parametrize("ceilings", [{}, {LISTED: {Action.READ}}], ids=["unlisted", "read-only"])
@pytest.mark.parametrize("verb", CHANGES)
async def test_an_agent_not_listed_to_modify_changes_no_assignee(
    world, open_session, verb, ceilings
) -> None:
    who, stored, change = CHANGES[verb]
    version = await in_review(world, open_session, stored)
    member = collaborating(world, open_session, who, ceilings=ceilings, agent=LISTED)
    with pytest.raises(Forbidden, match="agent"):
        await change(member, version)
    assert await assignees_of(open_session) == stored


@pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")  # INV-2
@pytest.mark.parametrize("verb", CHANGES)
async def test_a_user_with_modify_prohibited_changes_no_assignee(world, open_session, verb) -> None:
    who, stored, change = CHANGES[verb]
    version = await in_review(world, open_session, stored)
    bans = [ban(Action.MODIFY, TENANT, PRINCIPAL_OF[who])]
    with pytest.raises(Forbidden):
        await change(collaborating(world, open_session, who, bans=bans), version)
    assert await assignees_of(open_session) == stored
