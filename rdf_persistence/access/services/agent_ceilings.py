"""The actions an agent may take for a user (enforcement-in-the-core D-1, DD-18)."""

from collections.abc import Mapping

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.core.domain.exceptions import Forbidden


class AgentCeilings:
    """The ceiling of each agent the policy names; an agent it does not name may do nothing."""

    def __init__(self, ceilings: Mapping[str, set[Action]]) -> None:
        self._ceilings = ceilings

    def ceiling_of(self, agent: str) -> frozenset[Action]:
        """The actions the policy lists for ``agent``; none for an agent it does not name."""
        return frozenset(self._ceilings.get(agent, ()))

    def allows(self, caller: VerifiedCaller, action: Action) -> bool:
        """True without an agent; else when the agent is named and its ceiling allows ``action``."""
        if caller.agent is None:
            return True
        ceiling = self._ceilings.get(caller.agent)
        return ceiling is not None and (
            action in ceiling or (action == Action.READ and bool(ceiling))
        )

    def require(self, caller: VerifiedCaller, action: Action) -> None:
        """Raise unless the agent acting for ``caller``, if any, may take ``action``; none passes.

        Raises:
            Forbidden: The agent is not named in the policy, or its ceiling lacks ``action``
                (``read`` is allowed by any action of the ceiling).
        """
        if caller.agent is None:
            return
        if caller.agent not in self._ceilings:
            raise Forbidden("the agent may not act for users")
        if not self.allows(caller, action):
            raise Forbidden(f"{action.value} is beyond the agent's ceiling")
