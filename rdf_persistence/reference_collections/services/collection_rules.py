"""The listing a reference collection's membership rule stands for (reference-collections D-13)."""

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Filter,
    ListPlan,
    ListRequest,
)
from rdf_persistence.persistence.services.list_request import PATH
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)


def rule_filters(collection: ReferenceCollection) -> list[Filter]:
    """The listing filters of the collection's rule: one per equality, none for no rule.

    Raises:
        BadQuery: An equality names a path through references (D-13): no path reaches a guard.
    """
    rule = collection.membership_rule
    for e in rule.rule_equalities or [] if rule else []:
        if PATH in e.equals_slot:
            raise BadQuery(
                f"a membership rule takes a slot of {collection.member_class}, not a path"
            )
    return [
        Filter(slot=e.equals_slot, value=e.equals_value)
        for e in (rule.rule_equalities or [] if rule else [])
    ]


def rule_plan(listings: Listings, collection: ReferenceCollection) -> ListPlan:
    """The listing of the aggregates that meet the collection's rule.

    Raises:
        ValueError: The member class is not an aggregate root with a path.
        BadQuery: The rule names a slot or value a listing of the class refuses.
    """
    root = listings.served_root(collection.member_class)
    return listings.plan(root, ListRequest(filters=rule_filters(collection) or None))
