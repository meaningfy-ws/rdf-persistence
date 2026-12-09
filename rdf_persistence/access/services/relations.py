"""The one read of an aggregate's relations: what the caller is to the root (D-9)."""

from collections.abc import Awaitable, Callable, Collection

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import RelationCondition
from rdf_persistence.access.domain.relations import relations_for
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound


async def relations_to(
    policy: AccessPolicy,
    caller: VerifiedCaller,
    access: CallerAccess,
    root: str,
    assignees: Callable[[str], Awaitable[Collection[str]]],
) -> frozenset[RelationCondition]:
    """The relations the caller has to ``root``; ``assignees`` is read only when a grant names a relation role.

    A root the caller may not see, or whose assignees it may not read, counts as not assigned:
    the answer is no relation, never a refusal that would tell the root exists.
    """
    try:
        if not policy.holds_relation_role(caller, access, root):
            return frozenset()
        return relations_for(caller.principal, await assignees(root))
    except (NotFound, Forbidden):
        return frozenset()
