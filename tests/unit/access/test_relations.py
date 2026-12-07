"""The assignee relation is decided in one place (D-9)."""

import pytest

from rdf_persistence.access.domain.generated.rp_access import RelationCondition
from rdf_persistence.access.domain.relations import relations_for

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")


@pytest.mark.parametrize(
    ("assignees", "relations"),
    [
        (["ada", "bob"], frozenset({RelationCondition.ASSIGNEE})),
        (["bob"], frozenset()),
        ([], frozenset()),
    ],
    ids=["assigned", "not assigned", "no assignee"],
)
def test_a_principal_holds_the_assignee_relation_when_it_is_among_the_assignees(
    assignees, relations
):
    assert relations_for("ada", assignees) == relations, (
        "the assignee relation holds for an assignee only"
    )
