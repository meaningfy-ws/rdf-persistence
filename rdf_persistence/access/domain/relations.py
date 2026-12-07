"""The relations a principal has to an aggregate, as the access rules count them (D-9)."""

from collections.abc import Collection

from rdf_persistence.access.domain.generated.rp_access import RelationCondition


def relations_for(principal: str, assignees: Collection[str]) -> frozenset[RelationCondition]:
    """The relations ``principal`` has to the aggregate whose assignees are given: ``{assignee}`` or none."""
    return frozenset({RelationCondition.ASSIGNEE}) if principal in assignees else frozenset()
