"""The relations a principal has to an aggregate, as the access rules count them (D-9)."""

from collections.abc import Collection

from rdf_persistence.access.domain.generated.rp_access import RelationCondition


def relations_for(principal: str, assignees: Collection[str]) -> frozenset[RelationCondition]:
    """``{assignee}`` when ``principal`` is among ``assignees``, else nothing; the one place that is decided."""
    return frozenset({RelationCondition.ASSIGNEE}) if principal in assignees else frozenset()
