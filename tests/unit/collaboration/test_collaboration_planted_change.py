"""A change planted between a read and the transition that follows it (testkit-store-hook, ``FakeStore.after_read``).

Ada reads the book at ``v1``; the hook, armed before that read, makes bob move the book as the read
returns; Ada's ``transition`` with the ``v1`` she read then meets the version check.
"""

import pytest

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.testkit import FakeStore
from tests.toy import BOB, ROLES, role
from tests.unit.collaboration.collaboration_data import (
    B1,
    DRAFT,
    IN_REVIEW,
    collab,
    opened,
    status_of,
    version,
)

pytestmark = pytest.mark.spec(
    "rp-testkit",
    "A test can plant a change between a read and a write",
    "a change planted after a read",
)


@pytest.fixture(scope="module")
def rules(tmp_path_factory: pytest.TempPathFactory) -> AccessRules:
    """The toy roles, and a ``librarian`` that can also be granted on one aggregate."""
    path = tmp_path_factory.mktemp("roles") / "roles.yaml"
    path.write_text(
        ROLES.read_text() + "- {role: librarian, level: aggregate, actions: [read, modify]}\n"
    )
    return AccessRules(load_role_definitions(path))


async def test_a_change_planted_after_a_read_makes_the_transition_a_conflict(
    store: FakeStore, now, rules, session, ada, books
):
    calls: list[str] = []

    async def bob_moves_the_book() -> None:
        calls.append("ran")
        async with opened(store, now, BOB, rules) as other:
            bob = collab(rules, other, BOB, role("librarian", who=BOB))
            await bob.transition(B1, "in_review", if_version=await version(other, B1))

    store.after_read(B1, bob_moves_the_book)  # armed FIRST: the next read of b1 fires it
    read_status = await status_of(session, B1)  # a read of another shape: does not fire the hook
    assert read_status == [DRAFT], "the book starts in draft"
    assert calls == [], "a read that is not get_graph's does not fire the hook"

    _, _, v1 = await session.get_graph(B1)  # the hook fires on this read
    assert calls == ["ran"], "the callback ran once, on that read"

    with pytest.raises(Conflict):
        await ada.transition(B1, "in_review", if_version=v1)
    assert calls == ["ran"], "the hook is disarmed: the transition's own read did not fire it"
    assert await status_of(session, B1) == [IN_REVIEW], "the book stays where bob put it"
    assert v1 != await version(session, B1), "the version Ada read is no longer the stored one"
