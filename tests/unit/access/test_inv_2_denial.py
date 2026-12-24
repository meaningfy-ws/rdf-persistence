"""INV-2: denial wins, and what is not permitted is denied (assurance-retrofit)."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from rdf_persistence import Action, RelationCondition
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from tests.toy import (
    ADA,
    BOB,
    TENANT,
    ban,
    book_iri,
    caller,
    direct,
    graph_of,
    held,
    role,
    toy_rules,
)

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")

RULES = toy_rules()
BOOK = book_iri(1)
TARGETS = st.sampled_from([TENANT, graph_of(BOOK), graph_of(book_iri(2))])
WHO = st.sampled_from([ADA, BOB])
ACTION = st.sampled_from(list(Action))
GRANTS = st.one_of(
    st.builds(role, st.sampled_from(["librarian", "reader", "reviewer"]), TARGETS, WHO),
    st.builds(direct, ACTION, TARGETS, WHO),
)
GLOBAL_ROLES = st.lists(st.sampled_from(["admin", "app-editor", "stranger"]), max_size=2)
RELATIONS = st.sampled_from([frozenset(), frozenset({RelationCondition.ASSIGNEE})])


@given(
    grants=st.lists(
        GRANTS, max_size=4, unique_by=lambda g: (g.assignee, g.target, g.role, g.action)
    ),
    bans=st.lists(
        st.builds(ban, ACTION, TARGETS, WHO),
        max_size=3,
        unique_by=lambda b: (b.assignee, b.target, b.action),
    ),
    global_roles=GLOBAL_ROLES,
    target=st.sampled_from([TENANT, BOOK]),
    action=ACTION,
    relations=RELATIONS,
)
@example([role("librarian")], [ban(Action.MODIFY)], [], BOOK, Action.MODIFY, frozenset())
def test_require_passes_nothing_prohibited_or_ungranted(
    grants, bans, global_roles, target, action, relations
) -> None:
    scope = {TENANT} if target == TENANT else {TENANT, graph_of(target)}
    banned = any(
        b.assignee == ADA and b.target in scope and b.action in (action, Action.READ) for b in bans
    )
    granted = bool(global_roles) or any(g.assignee == ADA and g.target in scope for g in grants)
    try:
        RULES.require(
            caller(*global_roles),
            held(*grants, bans=bans or None),
            target,
            action,
            relations=relations,
        )
    except (Forbidden, NotFound):
        return
    assert not banned
    assert granted


# What the system roles of the toy's role file permit on the application's data.
SYSTEM = {"admin": {Action.READ}, "app-editor": {Action.READ, Action.MODIFY}}


@pytest.mark.spec("rp-access", "Application data is decided by global roles")
@given(global_roles=GLOBAL_ROLES, action=ACTION)
@example([], Action.READ)
def test_require_application_passes_only_what_a_global_role_permits(global_roles, action) -> None:
    try:
        RULES.require_application(caller(*global_roles), action)
    except Forbidden:
        return
    assert any(action in SYSTEM.get(name, set()) for name in global_roles)


@pytest.mark.spec("rp-access", "Creating a tenant is closed until the consumer names who may")
@given(global_roles=GLOBAL_ROLES, creator_roles=st.lists(st.sampled_from(["*", "admin", "Admin"])))
@example([], [])
def test_require_tenant_creation_passes_only_a_listed_creator(global_roles, creator_roles) -> None:
    try:
        RULES.require_tenant_creation(caller(*global_roles), creator_roles)
    except Forbidden:
        return
    assert "*" in creator_roles or any(name in creator_roles for name in global_roles)


@given(
    grants=st.lists(
        GRANTS, max_size=4, unique_by=lambda g: (g.assignee, g.target, g.role, g.action)
    ),
    bans=st.lists(
        st.builds(ban, ACTION, TARGETS, WHO),
        max_size=3,
        unique_by=lambda b: (b.assignee, b.target, b.action),
    ),
    action=ACTION,
)
@example([role("librarian")], [ban(Action.MODIFY)], Action.MODIFY)
def test_decide_verb_passes_no_move_whose_action_is_prohibited(grants, bans, action) -> None:
    scope = {TENANT, graph_of(BOOK)}
    banned = any(
        b.assignee == ADA and b.target in scope and b.action in (action, Action.READ) for b in bans
    )
    try:
        AccessPolicy.from_rules(RULES).decide_verb(
            caller(), held(*grants, bans=bans or None), BOOK, action
        )
    except (Forbidden, NotFound):
        return
    assert not banned
