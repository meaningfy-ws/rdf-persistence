"""The access policy: the user's decision first, then the ceiling of the agent acting for the user (D-1, D-9)."""

import pytest

from rdf_persistence import Action
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import Visibility
from rdf_persistence.access.domain.generated.rp_access import (
    AgentCeiling,
    PolicyDocument,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from tests.toy import ADA, BOB, ban, book_iri, caller, graph_of, held, role

AGENT_A = "https://example.org/agents/a"
AGENT_B = "https://example.org/agents/b"  # may modify: the user's rights still bound it
AGENT_C = "https://example.org/agents/c"  # annotate only: any listed action implies read
AGENT_D = "https://example.org/agents/d"  # administer only: not modify, so no tenant creation
AGENT_Z = "https://example.org/agents/z"
B1 = book_iri(1)
RELATION = frozenset({RelationCondition.ASSIGNEE})


def _definition(name, actions, level=RoleLevel.TENANT, relation=None):
    return RoleDefinition(role=name, level=level, actions=actions, relation=relation)


POLICY = AccessPolicy.from_document(
    PolicyDocument(
        roles=[
            _definition("editor", [Action.READ, Action.MODIFY, Action.DELETE]),
            _definition("reader", [Action.READ]),
            _definition("reviewer", [Action.ANNOTATE], relation=RelationCondition.ASSIGNEE),
            _definition("app-editor", [Action.MODIFY], RoleLevel.SYSTEM),
        ],
        agents=[
            AgentCeiling(agent=AGENT_A, actions=[Action.READ]),
            AgentCeiling(agent=AGENT_B, actions=[Action.READ, Action.MODIFY]),
            AgentCeiling(agent=AGENT_C, actions=[Action.ANNOTATE]),
            AgentCeiling(agent=AGENT_D, actions=[Action.ADMINISTER]),
        ],
    )
)
EDITOR = held(role("editor"))
OUTSIDER = held()
REVIEWER = held(role("reader"), role("reviewer"))


def _acting(agent, *global_roles):
    return caller(*global_roles).model_copy(update={"agent": agent})


@pytest.mark.parametrize(
    ("who", "access", "action", "relations", "outcome"),
    [
        (caller(), EDITOR, Action.MODIFY, frozenset(), None),  # TC-1.3-1
        (caller(), OUTSIDER, Action.READ, frozenset(), NotFound),  # TC-1.3-2
        (_acting(AGENT_A), EDITOR, Action.READ, frozenset(), None),  # TC-1.3-3, inside the ceiling
        (_acting(AGENT_A), EDITOR, Action.MODIFY, frozenset(), Forbidden),  # TC-1.3-3, beyond it
        (
            _acting(AGENT_C),
            EDITOR,
            Action.READ,
            frozenset(),
            None,
        ),  # any listed action implies read
        (_acting(AGENT_C), EDITOR, Action.MODIFY, frozenset(), Forbidden),  # but only read
        (_acting(AGENT_Z), EDITOR, Action.READ, frozenset(), Forbidden),  # TC-1.3-4
        (_acting(AGENT_A), OUTSIDER, Action.READ, frozenset(), NotFound),  # TC-1.3-5, user first
        # never more than the user: the ceiling allows modify, the reader may not
        (_acting(AGENT_B), held(role("reader")), Action.MODIFY, frozenset(), Forbidden),
        (caller(), REVIEWER, Action.ANNOTATE, frozenset(), Forbidden),  # TC-1.3-6 without
        (caller(), REVIEWER, Action.ANNOTATE, RELATION, None),  # TC-1.3-6 with
        (caller(), held(role("reviewer")), Action.READ, RELATION, NotFound),  # TC-1.3-6b, DD-6
    ],
    ids=[
        "editor modifies",
        "outsider reads: not found",
        "agent within its ceiling",
        "agent beyond its ceiling",
        "agent listing only annotate reads",
        "agent listing only annotate may not modify",
        "agent the policy does not name",
        "agent for an outsider: the user's not found first",
        "agent allowed modify, for a reader: the user's forbidden",
        "relation role without the relation",
        "relation role with the relation",
        "a relation role reveals nothing",
    ],
)
@pytest.mark.spec(
    "rp-access", "A service agent acts with at most its user's rights", "never more than the user"
)
def test_decide_answers_the_user_first_then_the_agent_ceiling(
    who, access, action, relations, outcome
):
    if outcome is None:
        POLICY.decide(who, access, B1, action, relations=relations)
        return
    with pytest.raises(outcome):
        POLICY.decide(who, access, B1, action, relations=relations)


@pytest.mark.parametrize(
    ("who", "access", "action", "outcome", "message"),
    [
        (caller(), held(role("reader")), Action.MODIFY, None, ""),  # its own table, no grant of it
        (_acting(AGENT_B), EDITOR, Action.MODIFY, None, ""),  # ceiling lists it
        (caller(), OUTSIDER, Action.MODIFY, NotFound, ""),  # the user sees nothing
        (_acting(AGENT_A), EDITOR, Action.MODIFY, Forbidden, ""),  # ceiling lacks it
        (_acting(AGENT_A), OUTSIDER, Action.MODIFY, NotFound, ""),  # the user's step first
        (
            caller(),
            held(role("editor"), bans=[ban(Action.MODIFY, graph_of(B1))]),
            Action.MODIFY,
            Forbidden,
            "modify is prohibited",
        ),
        (
            caller(),
            held(role("editor"), bans=[ban(Action.ANNOTATE, graph_of(B1))]),
            Action.MODIFY,
            None,
            "",
        ),  # a Prohibition of another action does not bite
    ],
    ids=[
        "no agent, right from its own table",
        "agent within its ceiling",
        "user sees nothing: not found",
        "agent beyond its ceiling",
        "agent for an outsider: not found first",
        "a Prohibition of the action",
        "a Prohibition of another action",
    ],
)
@pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")
def test_decide_verb_does_the_user_step_the_ceiling_and_the_prohibition(
    who, access, action, outcome, message
):
    if outcome is None:
        assert POLICY.decide_verb(who, access, B1, action) is None, "the verb is allowed"
        return
    with pytest.raises(outcome, match=message or None):
        POLICY.decide_verb(who, access, B1, action)


@pytest.mark.parametrize(
    ("role_name", "expected"), [("editor", True), ("ghost", False)], ids=["defined", "undefined"]
)
@pytest.mark.spec("rp-access", "Access is checked below every surface")
def test_defines_answers_for_the_role_table(role_name, expected):
    assert POLICY.defines(role_name) is expected, f"{role_name} defined: {expected}"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
def test_visible_graphs_lists_what_a_prohibition_of_read_hides():
    visibility = POLICY.visible_graphs(
        caller(), held(role("editor"), bans=[ban(Action.READ, graph_of(B1))])
    )
    assert visibility == Visibility(tenant_readable=True, hidden=[graph_of(B1)]), (
        "the tenant is readable and the banned graph is hidden"
    )


@pytest.mark.spec(none="design decision D-18")
def test_readable_slots_is_none_until_fine_grained_access():
    assert POLICY.readable_slots(caller(), EDITOR, None) is None, "no slot is protected yet"


@pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")
def test_an_agent_for_a_system_role_is_held_to_its_ceiling_on_the_application():
    agent = _acting(AGENT_A, "app-editor")
    with pytest.raises(Forbidden):
        POLICY.decide_application(agent, Action.MODIFY)


@pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")
def test_an_agent_whose_ceiling_lists_modify_may_modify_the_application():
    agent = _acting(AGENT_B, "app-editor")
    assert POLICY.decide_application(agent, Action.MODIFY) is None, "the ceiling lists modify"


@pytest.mark.spec(
    "rp-access",
    "Creating a tenant is closed until the consumer names who may",
    "an agent the policy does not name cannot create a tenant",
)
@pytest.mark.spec(
    "rp-access",
    "Creating a tenant is closed until the consumer names who may",
    "an agent whose ceiling lacks modify cannot create a tenant",
)
@pytest.mark.spec(
    "rp-access",
    "Creating a tenant is closed until the consumer names who may",
    "an agent whose ceiling lists modify may create a tenant",
)
@pytest.mark.parametrize(
    ("who", "outcome"),
    [
        (_acting(AGENT_Z, "founder"), Forbidden),
        (_acting(AGENT_A, "founder"), Forbidden),
        (_acting(AGENT_D, "founder"), Forbidden),
        (_acting(AGENT_B, "founder"), None),
        (_acting(AGENT_B, "reader"), Forbidden),
    ],
    ids=[
        "agent the policy does not name",
        "agent limited to reading",
        "agent listing only administer",
        "agent allowed modify, for a creator",
        "agent allowed modify, for a user who may not create",
    ],
)
def test_decide_tenant_creation_bounds_the_creator_by_the_agent_ceiling(who, outcome):
    if outcome is None:
        assert POLICY.decide_tenant_creation(who, ["founder"]) is None, "the agent may create"
        return
    with pytest.raises(outcome):
        POLICY.decide_tenant_creation(who, ["founder"])


@pytest.mark.parametrize(
    ("access", "held_relation"),
    [(REVIEWER, True), (EDITOR, False), (held(role("reviewer", who=BOB)), False)],
    ids=["reviewer", "editor", "another principal's grant"],
)
@pytest.mark.spec("rp-access", "A role may hold only for the aggregate's assignees")
def test_holds_relation_role_when_a_grant_names_a_relation_role(access, held_relation):
    assert POLICY.holds_relation_role(caller(principal=ADA), access, B1) is held_relation, (
        "only the caller's own grant of a relation role counts"
    )


@pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")
def test_a_policy_from_rules_alone_refuses_an_agent_it_does_not_name():
    policy = AccessPolicy.from_rules(POLICY.rules)
    with pytest.raises(Forbidden):
        policy.decide(_acting(AGENT_A), EDITOR, B1, Action.READ)


@pytest.mark.parametrize(
    ("who", "action", "outcome"),
    [
        (_acting(AGENT_A), Action.READ, None),
        (_acting(AGENT_A), Action.MODIFY, Forbidden),
    ],
    ids=["agent within its ceiling", "agent beyond its ceiling"],
)
@pytest.mark.spec("rp-access", "A service agent acts with at most its user's rights")
def test_with_rules_keeps_the_agent_ceilings(who, action, outcome):
    policy = POLICY.with_rules(AccessPolicy.from_rules(POLICY.rules).rules)
    if outcome is None:
        policy.decide(who, EDITOR, B1, action)
        return
    with pytest.raises(outcome):
        policy.decide(who, EDITOR, B1, action)
