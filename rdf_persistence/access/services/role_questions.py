"""The role questions ``AccessPolicy`` answers from its ``AccessRules`` (D-9).

A part of the policy's face with one reason to change, the roles a caller holds: ``AccessPolicy``
inherits it and sets ``_rules``. No agent ceiling applies here.
"""

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import RelationCondition
from rdf_persistence.access.services.access import AccessRules


class RoleQuestions:
    """The questions about the roles a caller holds on a target."""

    _rules: AccessRules

    def roles(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        target_iri: str,
        *,
        relations: frozenset[RelationCondition] = frozenset(),
    ) -> set[str]:
        """The roles ``caller`` holds on ``target_iri`` (``AccessRules.roles``); an agent's ceiling removes none.

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        return self._rules.roles(caller, access, target_iri, relations=relations)

    def holds_relation_role(
        self, caller: VerifiedCaller, access: CallerAccess, target_iri: str
    ) -> bool:
        """True when a grant of ``caller`` in scope of ``target_iri`` names a role that requires a relation.

        The guard reads the root's assignees only then (D-9).

        Raises:
            NotFound: ``target_iri`` is not the tenant or one of its aggregates.
        """
        with_relation = self._rules.roles(
            caller, access, target_iri, relations=frozenset({RelationCondition.ASSIGNEE})
        )
        return bool(with_relation - self._rules.roles(caller, access, target_iri))
