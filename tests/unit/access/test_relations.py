"""The assignee relation is decided in one place (D-9)."""

import pytest

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    PolicyDocument,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.domain.relations import relations_for
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.relations import relations_to
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from tests.toy import ADA, BOB, book_iri, caller, held, role

B1 = book_iri(1)
POLICY = AccessPolicy.from_document(
    PolicyDocument(
        roles=[
            RoleDefinition(role="reader", level=RoleLevel.TENANT, actions=[Action.READ]),
            RoleDefinition(
                role="reviewer",
                level=RoleLevel.TENANT,
                actions=[Action.READ, Action.MODIFY],
                relation=RelationCondition.ASSIGNEE,
            ),
        ]
    )
)

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")


@pytest.mark.parametrize(
    ("assignees", "relations"),
    [
        (["ada", "bob"], frozenset({RelationCondition.ASSIGNEE})),
        (["bob"], frozenset()),
    ],
    ids=["assigned", "not assigned"],
)
def test_a_principal_holds_the_assignee_relation_when_it_is_among_the_assignees(
    assignees, relations
):
    assert relations_for("ada", assignees) == relations, (
        "the assignee relation holds for an assignee only"
    )


class _Assignees:
    """The fake of the assignees reader: what it answers or raises, and how often it was asked."""

    def __init__(self, *principals: str, refusal: Exception | None = None) -> None:
        self._principals = frozenset(principals)
        self._refusal = refusal
        self.calls = 0

    async def __call__(self, root: str) -> frozenset[str]:
        self.calls += 1
        if self._refusal is not None:
            raise self._refusal
        return self._principals


@pytest.mark.parametrize(
    ("grants", "target", "reader", "relations", "reads"),
    [
        (("reviewer",), B1, _Assignees(ADA), {RelationCondition.ASSIGNEE}, 1),
        (("reviewer",), B1, _Assignees(BOB), set(), 1),
        (("reviewer",), B1, _Assignees(refusal=Forbidden("x")), set(), 1),
        (("reviewer",), B1, _Assignees(refusal=NotFound("x")), set(), 1),
        (("reader",), B1, _Assignees(ADA), set(), 0),
        (("reviewer",), "https://example.org/elsewhere", _Assignees(ADA), set(), 0),
    ],
    ids=["assigned", "not assigned", "read forbidden", "read not found", "plain role", "unknown"],
)
async def test_the_relations_are_read_only_for_a_relation_role(
    grants, target, reader, relations, reads
):
    access = held(*(role(name) for name in grants))
    before = reader.calls  # the parametrized fake outlives a run: mutmut repeats it in one process
    held_relations = await relations_to(POLICY, caller(), access, target, reader)
    assert held_relations == relations, "the assignee relation, or none when it cannot be shown"
    asked = reader.calls - before
    assert asked == reads, "the assignees are read once, and only for a relation role"
