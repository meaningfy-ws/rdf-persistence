"""``AccessPolicy.within_ceiling``: the agent's ceiling alone, for a verb that decides with the user's roles (mcp-surface D-5, DD-1; TC-3.2-15)."""

import pytest

from rdf_persistence import Action
from rdf_persistence.access.domain.generated.rp_access import AgentCeiling, PolicyDocument
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden
from tests.toy import caller

pytestmark = pytest.mark.spec(none="tooling; the ceiling of a move (mcp-surface D-5)")

NAMED = "https://example.org/agents/named"
ANNOTATING = "https://example.org/agents/annotating"
UNNAMED = "https://example.org/agents/unnamed"
POLICY = AccessPolicy.from_document(
    PolicyDocument(
        roles=[],
        agents=[
            AgentCeiling(agent=NAMED, actions=[Action.READ, Action.MODIFY]),
            AgentCeiling(agent=ANNOTATING, actions=[Action.ANNOTATE]),
        ],
    )
)


@pytest.mark.parametrize(
    ("agent", "action", "refused"),
    [
        (None, Action.MODIFY, False),  # no agent: the user's own call
        (UNNAMED, Action.MODIFY, True),  # an agent the policy does not name
        (NAMED, Action.MODIFY, False),
        (NAMED, Action.ANNOTATE, True),  # the ceiling lacks it
        (ANNOTATING, Action.READ, False),  # any listed action implies read
    ],
    ids=["no-agent", "unnamed", "listed", "not-listed", "read-implied"],
)
def test_the_ceiling_alone_decides_for_an_agent(
    agent: str | None, action: Action, refused: bool
) -> None:
    who = caller().model_copy(update={"agent": agent})
    if refused:
        with pytest.raises(Forbidden):
            POLICY.within_ceiling(who, action)
    else:
        POLICY.within_ceiling(who, action)  # does not raise
