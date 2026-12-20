"""The roles a level defines, for the roles a comment may address (D-3)."""

import pytest

from rdf_persistence import Action, RoleLevel
from rdf_persistence.access.domain.generated.rp_access import RelationCondition, RoleDefinition
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy

pytestmark = pytest.mark.spec("rp-discussion", confidence="medium")


def define(role: str, level: RoleLevel, relation: RelationCondition | None = None):
    return RoleDefinition(role=role, level=level, actions=[Action.READ], relation=relation)


RULES = AccessRules(
    [
        define("root", RoleLevel.SYSTEM),
        define("librarian", RoleLevel.TENANT),
        define("reviewer", RoleLevel.TENANT, RelationCondition.ASSIGNEE),
        define("owner", RoleLevel.AGGREGATE),
        define("shared", RoleLevel.TENANT),
        define("shared", RoleLevel.AGGREGATE),
    ]
)


@pytest.mark.parametrize(
    ("levels", "expected"),
    [
        ((RoleLevel.SYSTEM,), ["root"]),
        ((RoleLevel.TENANT,), ["librarian", "reviewer", "shared"]),  # a relation role counts
        ((RoleLevel.AGGREGATE,), ["owner", "shared"]),
        ((RoleLevel.TENANT, RoleLevel.AGGREGATE), ["librarian", "owner", "reviewer", "shared"]),
        ((), []),
    ],
)
def test_roles_at_lists_the_sorted_roles_of_the_levels_asked_once_each(levels, expected):
    assert RULES.roles_at(*levels) == expected
    assert AccessPolicy.from_rules(RULES).roles_at(*levels) == expected
