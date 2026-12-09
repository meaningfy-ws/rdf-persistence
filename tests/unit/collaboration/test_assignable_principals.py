"""``assignable_principals``: who a tenant's whole access record lets be assigned (collaboration-for-clients D-2)."""

import pytest

from rdf_persistence import AccessRules, load_role_definitions
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import CallerAccess
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.assignments import assignable_principals
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import Assignable
from tests.toy import ROLES

REQUIREMENT = "A tenant lists the principals who may be assigned"
GRANTED = pytest.mark.spec("rp-workflow", REQUIREMENT, "the granted people with their names")
PROHIBITED = pytest.mark.spec("rp-workflow", REQUIREMENT, "a prohibited reader is not listed")

TENANT = "https://example.org/ns/library/tenants/t-1"
BOOK = f"{TENANT}/books/b1"
P1, P2, P3 = (f"https://example.org/people/p{n}" for n in (1, 2, 3))


def _listed(grants: list[Grant], prohibitions: list[Prohibition] | None = None) -> list[Assignable]:
    access = CallerAccess(
        tenant=TENANT, state=TenantState.ACTIVE, grants=grants, prohibitions=prohibitions
    )
    policy = AccessPolicy.from_rules(AccessRules(load_role_definitions(ROLES)))
    return assignable_principals(access, policy, TENANT)


@GRANTED
def test_tenant_grants_are_listed_by_principal_with_sorted_roles() -> None:
    listed = _listed(
        [
            Grant(assignee=P2, target=TENANT, role="reader"),
            Grant(assignee=P2, target=TENANT, role="librarian"),
            Grant(assignee=P1, target=TENANT, role="reader"),
        ]
    )
    assert listed == [
        Assignable(assignable_principal=P1, assignable_roles=["reader"]),
        Assignable(assignable_principal=P2, assignable_roles=["librarian", "reader"]),
    ], "sorted by principal, each with its roles sorted"


@GRANTED
def test_a_direct_action_grant_lists_the_principal_with_no_role() -> None:
    listed = _listed([Grant(assignee=P1, target=TENANT, action=Action.READ)])
    assert listed == [Assignable(assignable_principal=P1, assignable_roles=[])], (
        "read by action, no role to name"
    )


@PROHIBITED
def test_a_read_prohibition_removes_the_principal() -> None:
    listed = _listed(
        [
            Grant(assignee=P1, target=TENANT, role="reader"),
            Grant(assignee=P2, target=TENANT, role="reader"),
        ],
        [Prohibition(assignee=P1, target=TENANT, action=Action.READ)],
    )
    assert [a.assignable_principal for a in listed] == [P2], "only the prohibited principal is gone"


@GRANTED
def test_an_aggregate_level_grant_does_not_list_the_principal() -> None:
    listed = _listed(
        [
            Grant(assignee=P3, target=BOOK, role="reader"),
            Grant(assignee=P1, target=TENANT, role="reader"),
        ]
    )
    assert [a.assignable_principal for a in listed] == [P1], "P3 holds a role on one book only"
