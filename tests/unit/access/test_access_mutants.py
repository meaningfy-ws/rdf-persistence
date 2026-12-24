"""The decisions of the role table, the policy and the guard that the mutation run found untested (task 5.4).

Policies are built inside the tests, so the mutation run sees which test builds them.
"""

import pytest

from rdf_persistence import Action, RelationCondition, VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import (
    AgentCeiling,
    PolicyDocument,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.access_contracts import a_grant_or_role_permits
from rdf_persistence.access.services.agent_ceilings import AgentCeilings
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_contracts import (
    agent_is_listed_for,
    no_prohibition_applies_to_the_verb,
)
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from tests.toy import (
    ADA,
    BOB,
    SETTINGS,
    TENANT,
    ban,
    book_iri,
    caller,
    graph_of,
    held,
    role,
)

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")

B1, B4, C1 = book_iri(1), book_iri(4), book_iri(11)
AGENT = "https://example.org/agents/listed"


def _definition(name, actions, level=RoleLevel.TENANT, relation=None):
    return RoleDefinition(role=name, level=level, actions=actions, relation=relation)


def policy(ceilings: dict[str, list[Action]] | None = None) -> AccessPolicy:
    return AccessPolicy.from_document(
        PolicyDocument(
            roles=[
                _definition("editor", [Action.READ, Action.MODIFY, Action.DELETE]),
                _definition("reader", [Action.READ]),
                _definition("writer", [Action.READ, Action.MODIFY], RoleLevel.AGGREGATE),
                _definition("reviewer", [Action.MODIFY], relation=RelationCondition.ASSIGNEE),
                _definition("app-editor", [Action.MODIFY], RoleLevel.SYSTEM),
            ],
            agents=[
                AgentCeiling(agent=a, actions=actions) for a, actions in (ceilings or {}).items()
            ],
        )
    )


class AssigneesByRoot:
    """A fake of the assignees reader: Ada is assigned to ``B1`` and to nothing else."""

    async def __call__(self, root: str) -> frozenset[str]:
        return frozenset({ADA}) if root == B1 else frozenset()


ASSIGNEE = frozenset({RelationCondition.ASSIGNEE})
REVIEWING = (role("reader"), role("reviewer"))


async def test_what_the_assignee_holds_counts_the_relation_role():
    guard = CallerGuard(policy(), caller(), held(*REVIEWING), assignees=AssigneesByRoot())
    actions, roles = await guard.held(B1)
    assert roles == {"reader", "reviewer"}, "the relation role is held by the assignee"
    assert Action.MODIFY in actions, "and its action is allowed"


def test_the_policy_may_counts_the_relations_it_is_given():
    assert policy().may(caller(), held(*REVIEWING), B1, Action.MODIFY, relations=ASSIGNEE), (
        "an assignee may modify"
    )


def test_another_principals_relation_grant_permits_nothing():
    access = held(role("reader"), role("reviewer", who=BOB))
    with pytest.raises(Forbidden):
        policy().rules.require(caller(), access, B1, Action.MODIFY, relations=ASSIGNEE)


async def test_a_relation_role_without_an_assignees_reader_counts_for_nobody():
    guard = CallerGuard(policy(), caller(), held(*REVIEWING))
    with pytest.raises(Forbidden):
        await guard.decide(Action.MODIFY, B1)


@pytest.mark.parametrize(
    ("access", "may"),
    [
        (held(role("writer", graph_of(B1))), True),
        (held(role("writer", graph_of(B4))), False),
        (held(role("editor"), bans=[ban(Action.READ, graph_of(B1))]), False),
    ],
    ids=["granted on it", "granted elsewhere", "read banned"],
)
def test_may_read_answers_for_the_aggregate_asked(access, may):
    assert CallerGuard(policy(), caller(), access).may_read(B1) is may, "may_read"


@pytest.mark.parametrize(
    ("who", "refused"),
    [(caller("app-editor"), False), (caller("stranger"), True)],
    ids=["app editor", "stranger"],
)
async def test_an_application_guard_decides_an_action_by_global_roles(who, refused):
    guard = CallerGuard.application(policy(), who)
    if refused:
        with pytest.raises(Forbidden):
            await guard.decide(Action.MODIFY, B1)
    else:
        await guard.decide(Action.MODIFY, B1)


def test_the_guard_hides_the_graphs_banned_from_reading():
    access = held(role("editor"), bans=[ban(Action.READ, graph_of(B1))])
    assert CallerGuard(policy(), caller(), access).hidden() == {graph_of(B1)}, "the banned graph"


async def test_a_change_after_a_cascaded_part_is_still_checked():
    guard = CallerGuard(policy(), caller(), held(role("writer", graph_of(B1))))
    changes = [
        CommitChange(root=C1, kind=ChangeKind.CASCADED),
        CommitChange(root=B4, kind=ChangeKind.REPLACED),
    ]
    with pytest.raises(Forbidden):
        await guard.require_commit(changes)


async def test_a_create_is_decided_on_the_tenant_not_on_the_new_root():
    guard = CallerGuard(policy(), caller(), held(role("writer", graph_of(B4))))
    with pytest.raises(Forbidden):
        await guard.require_commit([CommitChange(root=B4, kind=ChangeKind.CREATED)])


@pytest.mark.parametrize(
    ("name", "grantable"),
    [("editor", True), ("writer", True), ("app-editor", False), ("stranger", False)],
    ids=["tenant role", "aggregate role", "system only", "undefined"],
)
def test_a_tenant_grants_only_roles_of_tenant_or_aggregate_level(name, grantable):
    subject = policy()
    assert subject.grantable(name) is grantable, "the policy's answer"
    assert subject.rules.grantable(name) is grantable, "the role table's answer"


def test_the_policy_names_the_agents_it_lists():
    subject = policy({AGENT: [Action.READ]})
    assert (subject.names_agent(AGENT), subject.names_agent(AGENT + "/other")) == (True, False), (
        "only a listed agent is named"
    )


def test_the_ceiling_of_an_unnamed_agent_is_empty():
    assert AgentCeilings({}).ceiling_of(AGENT) == frozenset(), "nothing is listed"


def test_a_policy_decides_under_the_iri_policy_of_its_document():
    iris = Iris(
        SETTINGS.model_copy(
            update={"iri_policy": IriPolicy(aggregate_template="{tenant}/x/{type}/{id}")}
        ),
        root_types=frozenset({"books"}),
    )
    document = PolicyDocument(roles=[_definition("reader", [Action.READ])])
    subject = AccessPolicy.from_document(document, iris)
    own = f"{TENANT}/x/books/00000000-0000-0000-0000-000000000001"
    assert subject.may(caller(), held(role("reader")), own, Action.READ), "its own aggregate form"
    with pytest.raises(NotFound):
        subject.decide(caller(), held(role("reader")), B1, Action.READ)


# The postconditions are called with facts the guarded bodies would never pass: they must say no.


def test_the_listed_condition_refuses_an_action_outside_the_ceiling():
    agent = VerifiedCaller(principal=ADA, agent=AGENT)
    assert not agent_is_listed_for(policy({AGENT: [Action.READ]}), agent, Action.MODIFY), (
        "modify is not listed"
    )


@pytest.mark.parametrize("banned", [Action.MODIFY, Action.READ], ids=["the action", "read"])
def test_the_verb_condition_refuses_a_prohibition_on_the_aggregate(banned):
    access = held(role("editor"), bans=[ban(banned, graph_of(B1))])
    assert not no_prohibition_applies_to_the_verb(policy(), caller(), access, B1, Action.MODIFY), (
        "a ban on the aggregate's graph applies"
    )


def test_the_permit_condition_counts_no_relation_role_without_the_relation():
    assert not a_grant_or_role_permits(
        policy().rules, caller(), held(*REVIEWING), B1, Action.MODIFY, frozenset()
    ), "the reviewer role needs the assignee"
