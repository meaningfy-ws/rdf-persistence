"""The postconditions of ``AccessPolicy``'s decisions (INV-3, and INV-2 for a verb): pure checks.

A parameter named ``self`` is the ``AccessPolicy`` whose method the condition is on; ``icontract``
passes every argument by name.
"""

from typing import TYPE_CHECKING

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.access_contracts import no_prohibition_applies

if TYPE_CHECKING:
    from rdf_persistence.access.services.policy import AccessPolicy


def agent_is_listed_for(self: "AccessPolicy", caller: VerifiedCaller, action: Action) -> bool:
    """No agent, or the action is in the agent's listed ceiling (``read``: any listed action)."""
    if caller.agent is None:
        return True
    ceiling = self._agents.ceiling_of(caller.agent)
    return action in ceiling or (action == Action.READ and bool(ceiling))


def agent_is_listed_to_modify(self: "AccessPolicy", caller: VerifiedCaller) -> bool:
    """``agent_is_listed_for`` ``modify``: tenant creation has no ``action`` argument."""
    return agent_is_listed_for(self, caller, Action.MODIFY)


def no_prohibition_applies_to_the_verb(
    self: "AccessPolicy",
    caller: VerifiedCaller,
    access: CallerAccess,
    iri: str,
    action: Action,
) -> bool:
    """``no_prohibition_applies``, under ``decide_verb``'s argument names."""
    return no_prohibition_applies(self.rules, caller, access, iri, action)
