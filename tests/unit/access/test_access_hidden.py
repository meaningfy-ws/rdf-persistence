"""Which aggregates a listing leaves out for a caller: the ones a Prohibition of ``read`` names (PD-9)."""

import pytest

from rdf_persistence import Action
from rdf_persistence.access.services.access import AccessRules, load_role_definitions
from tests.toy import ADA, BOB, ROLES, ban, book_iri, caller, graph_of, held, role

pytestmark = pytest.mark.spec("rp-access", "Access is decided per tenant and per aggregate")

RULES = AccessRules(load_role_definitions(ROLES))
ONE, TWO = graph_of(book_iri(1)), graph_of(book_iri(2))


@pytest.mark.parametrize(
    ("bans", "hidden"),
    [
        ([], []),
        ([ban(Action.READ, ONE)], [ONE]),
        ([ban(Action.READ, TWO), ban(Action.READ, ONE)], [ONE, TWO]),
        ([ban(Action.MODIFY, ONE)], []),
        ([ban(Action.DELETE, ONE)], []),
        ([ban(Action.READ, ONE, who=BOB)], []),
        ([ban(Action.READ, ONE), ban(Action.READ, ONE)], [ONE]),
    ],
    ids=[
        "no prohibition",
        "read of one book",
        "two books, sorted",
        "a prohibition of modify still lists the book",
        "a prohibition of delete still lists the book",
        "another principal's prohibition",
        "the same one twice",
    ],
)
def test_a_listing_leaves_out_the_aggregates_the_caller_is_prohibited_from_reading(bans, hidden):
    assert RULES.hidden_graphs(caller(principal=ADA), held(role("reader"), bans=bans)) == hidden, (
        "the hidden graphs are exactly those the caller is banned from reading"
    )


@pytest.mark.parametrize(
    ("bans", "action", "implied", "targets"),
    [
        (
            [ban(Action.READ, ONE)],
            Action.MODIFY,
            True,
            {ONE},
        ),  # a ban of read forbids what implies it
        ([ban(Action.READ, ONE)], Action.MODIFY, False, set()),  # exact: only the action itself
        ([ban(Action.READ, ONE)], Action.READ, True, {ONE}),
        ([ban(Action.READ, ONE)], Action.READ, False, {ONE}),
        ([ban(Action.DELETE, ONE)], Action.DELETE, False, {ONE}),
        (
            [ban(Action.DELETE, ONE)],
            Action.READ,
            True,
            set(),
        ),  # a ban of delete does not forbid read
        ([ban(Action.MODIFY, ONE), ban(Action.DELETE, TWO)], Action.DELETE, True, {TWO}),
        ([ban(Action.READ, ONE, who=BOB)], Action.READ, True, set()),  # another principal's
        ([], Action.READ, True, set()),
    ],
    ids=[
        "implied: read ban forbids modify",
        "exact: read ban does not forbid modify",
        "implied: read ban forbids read",
        "exact: read ban forbids read",
        "exact: delete ban forbids delete",
        "implied: delete ban does not forbid read",
        "only the targets of the action",
        "another principal's prohibition",
        "no prohibition",
    ],
)
def test_the_targets_of_the_prohibitions_that_forbid_an_action(bans, action, implied, targets):
    found = AccessRules.prohibited_targets(
        caller(principal=ADA), held(role("reader"), bans=bans), action, implied=implied
    )
    assert found == targets, (
        "the targets are those of the caller's prohibitions that forbid the action"
    )
