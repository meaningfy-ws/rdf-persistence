"""The caller's guard: what a commit may do, the assignee condition, the trusted block (enforcement-in-the-core D-5)."""

import anyio
import pytest

from rdf_persistence import Action, VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import (
    AgentCeiling,
    PolicyDocument,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from tests.toy import ADA, BOB, ban, book_iri, caller, graph_of, held, role

B1, B4, C1 = book_iri(1), book_iri(4), book_iri(11)


def _definition(name, actions, level=RoleLevel.TENANT, relation=None):
    return RoleDefinition(role=name, level=level, actions=actions, relation=relation)


POLICY = AccessPolicy.from_document(
    PolicyDocument(
        roles=[
            _definition("editor", [Action.READ, Action.MODIFY, Action.DELETE]),
            _definition("reader", [Action.READ]),
            _definition("one-editor", [Action.READ, Action.DELETE], RoleLevel.AGGREGATE),
            _definition(
                "reviewer", [Action.READ, Action.MODIFY], relation=RelationCondition.ASSIGNEE
            ),
            _definition("app-editor", [Action.MODIFY], RoleLevel.SYSTEM),
        ]
    )
)


class Assignees:
    """The fake of the assignees reader: the assignees it answers with, and how often it was asked."""

    def __init__(self, *principals: str, refusal: Exception | None = None) -> None:
        self._principals = frozenset(principals)
        self._refusal = refusal
        self.calls = 0

    async def __call__(self, root: str) -> frozenset[str]:
        self.calls += 1
        if self._refusal is not None:
            raise self._refusal
        return self._principals


def _change(root: str, kind: ChangeKind) -> CommitChange:
    return CommitChange(root=root, kind=kind)


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_a_reader_may_not_create():
    """TC-2.2-1."""
    guard = CallerGuard(POLICY, caller(), held(role("reader")))
    with pytest.raises(Forbidden):
        await guard.require_commit([_change(B4, ChangeKind.CREATED)])


@pytest.mark.spec("rp-access", "Access is checked below every surface")
@pytest.mark.parametrize(
    ("access", "outcome"),
    [
        (held(role("editor"), bans=[ban(Action.DELETE, graph_of(C1))]), Forbidden),  # TC-2.2-2
        (
            held(role("one-editor", graph_of(B1))),
            None,
        ),  # no grant on the part: the whole's delete is enough (DD-31)
        (
            held(role("editor"), bans=[ban(Action.READ, graph_of(C1))]),
            None,
        ),  # a read ban only veils the part
        (held(role("editor")), None),  # no prohibition: the part follows the whole
        (
            held(role("editor"), bans=[ban(Action.DELETE, graph_of(C1), who=BOB)]),
            None,
        ),  # a ban on another principal is no ban on this one
        (
            held(role("editor"), bans=[ban(Action.DELETE)]),
            Forbidden,
        ),  # a ban on the whole tenant (the whole's own delete is refused first)
        (held(), Forbidden),  # no grant: the whole is not visible, and is refused as forbidden
    ],
)
async def test_a_cascaded_part_follows_the_whole_unless_prohibited(access, outcome):
    """TC-2.2-2: the first refusal is raised and it names no hidden part (DD-29, DD-31)."""
    guard = CallerGuard(POLICY, caller(), access)
    changes = [_change(B1, ChangeKind.REMOVED), _change(C1, ChangeKind.CASCADED)]
    if outcome is None:
        await guard.require_commit(changes)
        return
    with pytest.raises(outcome) as refused:
        await guard.require_commit(changes)
    assert str(refused.value) == "delete is not permitted", "the refusal names no part"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_a_tenant_wide_delete_ban_refuses_a_cascaded_part_alone():
    guard = CallerGuard(POLICY, caller(), held(role("editor"), bans=[ban(Action.DELETE)]))
    with pytest.raises(Forbidden) as refused:
        await guard.require_commit([_change(C1, ChangeKind.CASCADED)])
    assert str(refused.value) == "delete is not permitted", "the refusal names no part"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_a_relation_role_without_the_action_does_not_let_the_assignee_through():
    assignees = Assignees(ADA)
    guard = CallerGuard(
        POLICY, caller(), held(role("reader"), role("reviewer")), assignees=assignees
    )
    with pytest.raises(Forbidden) as refused:
        await guard.require_commit([_change(B1, ChangeKind.REMOVED)])  # reviewer may not delete
    assert str(refused.value) == "delete is not permitted", "the second decision refuses"
    assert assignees.calls == 1, "the assignees were read, then the relation role was tried"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
@pytest.mark.parametrize(
    ("access", "outcome"),
    [
        (held(role("editor")), None),
        (held(role("reader")), None),
        (held(role("one-editor", graph_of(B1))), Forbidden),  # one aggregate is no listing (L1-W3)
        (held(), Forbidden),
    ],
)
def test_a_listing_asks_a_read_on_the_tenant(access, outcome):
    guard = CallerGuard(POLICY, caller(), access)
    if outcome is None:
        guard.require_listing()
        return
    with pytest.raises(outcome) as refused:
        guard.require_listing()
    assert str(refused.value) == "read is not permitted", "the refusal names nothing"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
def test_an_application_guard_always_lists():
    CallerGuard.application(POLICY, caller("owner")).require_listing()


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_an_application_guard_holds_no_roles():
    guard = CallerGuard.application(POLICY, caller("owner"))
    assert await guard.held(B1) == ([], set()), "no access record, so no action and no role"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_an_agent_without_modify_still_holds_the_role_but_not_the_action():
    agent = "https://example.org/agents/reader"
    policy = AccessPolicy.from_document(
        PolicyDocument(
            roles=[_definition("editor", [Action.READ, Action.MODIFY])],
            agents=[AgentCeiling(agent=agent, actions=[Action.READ])],
        )
    )
    on_behalf = VerifiedCaller(principal=ADA, global_roles=None, agent=agent)
    guard = CallerGuard(policy, on_behalf, held(role("editor")))
    actions, roles = await guard.held(B1)
    assert roles == {"editor"}, "the role is the user's: the ceiling removes none"
    assert Action.MODIFY not in actions, "the ceiling lacks modify, so the action is not allowed"
    assert Action.READ in actions, "read is within the ceiling"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_an_application_guard_passes_a_cascaded_part():
    guard = CallerGuard.application(POLICY, caller("app-editor"))
    await guard.require_commit([_change(C1, ChangeKind.CASCADED)])


@pytest.mark.spec("rp-access", "A role may hold only for the aggregate's assignees")
@pytest.mark.parametrize(
    ("assigned", "refusal", "outcome"),
    [
        ((ADA,), None, None),  # TC-2.2-3
        ((BOB,), None, Forbidden),  # TC-2.2-4
        ((), Forbidden("hidden-root-detail"), Forbidden),  # a refused read counts as not assigned
    ],
)
async def test_a_relation_role_counts_for_the_assignee_only(assigned, refusal, outcome):
    assignees = Assignees(*assigned, refusal=refusal)
    guard = CallerGuard(
        POLICY, caller(), held(role("reader"), role("reviewer")), assignees=assignees
    )
    changes = [_change(B1, ChangeKind.REPLACED)]
    if outcome is None:
        await guard.require_commit(changes)
    else:
        with pytest.raises(outcome) as refused:
            await guard.require_commit(changes)
        assert str(refused.value) == "modify is not permitted", "the refusal names nothing else"
    assert assignees.calls == 1, "the assignees are read once, and only for a relation role"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_a_plain_grant_reads_no_assignees():
    """TC-2.2-5."""
    assignees = Assignees()
    guard = CallerGuard(POLICY, caller(), held(role("editor")), assignees=assignees)
    await guard.require_commit([_change(B1, ChangeKind.REPLACED)])
    assert assignees.calls == 0, "a caller whose grant needs no relation costs no read"


@pytest.mark.spec("rp-access", "A role may hold only for the aggregate's assignees")
@pytest.mark.parametrize(
    ("action", "reads"),
    [
        (Action.READ, 0),  # a relation role never grants read, so the check reads no assignee
        (Action.MODIFY, 1),  # the relation role may grant it: the assignees are read, once
    ],
)
async def test_a_decision_reads_the_assignees_only_for_an_action_a_relation_role_may_grant(
    action, reads
):
    assignees = Assignees(ADA)
    guard = CallerGuard(
        POLICY, caller(), held(role("reader"), role("reviewer")), assignees=assignees
    )
    await guard.decide(action, B1)  # the reader reads; the assigned reviewer modifies
    assert assignees.calls == reads, f"{action.value} costs {reads} assignee read(s)"


@pytest.mark.spec("rp-access", "A role may hold only for the aggregate's assignees")
async def test_an_assigned_caller_with_only_a_relation_role_is_refused_read_with_no_assignee_read():
    assignees = Assignees(ADA)
    guard = CallerGuard(POLICY, caller(), held(role("reviewer")), assignees=assignees)
    with pytest.raises(NotFound):  # a relation role grants no read: nothing of B1 is visible
        await guard.decide(Action.READ, B1)
    assert assignees.calls == 0, "the refusal came with no assignee read"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
async def test_the_trusted_mark_is_task_local():
    """TC-2.2-6: a task started outside the block is not trusted."""
    guard = CallerGuard(POLICY, caller(), held(role("editor")))
    inside, outside = anyio.Event(), anyio.Event()
    seen: dict[str, bool] = {}

    async def trusted_task():
        with guard.trusted("comment"):
            seen["a"] = guard.is_trusted
            inside.set()
            await outside.wait()
        seen["a_after"] = guard.is_trusted

    async def other_task():
        await inside.wait()
        seen["b"] = guard.is_trusted
        outside.set()

    async with anyio.create_task_group() as group:
        group.start_soon(trusted_task)
        group.start_soon(other_task)
    assert (seen["a"], seen["b"]) == (True, False), "the mark leaked to a task outside the block"
    assert seen["a_after"] is False, "the mark outlived the block"
    assert guard.is_trusted is False, "the mark outlived the block in the parent task"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
@pytest.mark.parametrize(
    ("who", "outcome"),
    [(caller("app-editor"), None), (caller("owner"), Forbidden)],  # TC-2.2-7
)
async def test_an_application_guard_decides_on_the_application(who, outcome):
    guard = CallerGuard.application(POLICY, who)
    changes = [_change(B1, ChangeKind.CREATED)]
    if outcome is None:
        await guard.require_commit(changes)
    else:
        with pytest.raises(outcome):
            await guard.require_commit(changes)
    assert guard.hidden() == frozenset(), "an application session hides no graph"


@pytest.mark.spec("rp-access", "Access is checked below every surface")
def test_trusted_opens_one_span(spans):
    """TC-2.2-8."""
    guard = CallerGuard(POLICY, caller(), held(role("editor")))
    with guard.trusted("comment"):
        pass
    finished = [span for span in spans() if span.name == "rp.access.trusted"]
    assert len(finished) == 1, "one span per trusted block"
    assert finished[0].attributes["rp.access.verb"] == "comment", "the verb names the span"
