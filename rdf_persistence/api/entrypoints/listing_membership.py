"""``held_plan``: a listing's membership filters, resolved to the IRIs the caller may read (listing-queries D-3).

``held_by`` and ``not_held_by`` name collections; the listing's query needs the aggregates they hold.
This is where the two meet, in the API entrypoint: ``persistence/services`` never imports
``collaboration``. The members are ``Collaboration.members``' own, for the caller and the same ``deep``
(DEC-5, DEC-6); no rule is evaluated here and no ``Authorised`` is built by hand.
"""

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListPlan


async def held_plan(
    kit: ServiceKit, caller: VerifiedCaller, access: CallerAccess, plan: ListPlan
) -> ListPlan:
    """``plan`` with ``held_iris`` and ``excluded_iris`` set from its ``held_by`` and ``not_held_by``.

    A plan that names neither collection is returned as it is. Each collection is read as the members
    route reads it: the caller needs ``read`` on it, and its members are those the caller may read.

    Raises:
        BadQuery: The schema has no collections, or an IRI is no reference collection.
        NotFound: The caller can see nothing of a collection, or it has no graph.
        Forbidden: The caller may see a collection but not read it.
        StoredDataInvalid: A collection read cannot be decoded, or its rule is no longer accepted.
    """
    if plan.held_by is None and plan.not_held_by is None:
        return plan
    tenant = Gate.authorised(caller, access, access.tenant)
    deep = bool(plan.held_deep)
    held = None if plan.held_by is None else await _members(kit, tenant, plan.held_by, deep)
    left_out = (
        None if plan.not_held_by is None else await _members(kit, tenant, plan.not_held_by, deep)
    )
    return plan.replaced(held_iris=held, excluded_iris=left_out)


async def _members(kit: ServiceKit, tenant: Authorised, iri: str, deep: bool) -> list[str]:
    """The members of the collection ``iri`` the caller may read, once the caller may read it."""
    checked = await kit.authorise_related(tenant, iri, Action.READ)
    try:
        async with kit.collaboration(checked) as collaboration:
            listed = await collaboration.members(iri, deep=deep)
    except LookupError as refused:
        raise BadQuery("the service has no collections to filter by") from refused
    return list(listed.member_iris or [])
