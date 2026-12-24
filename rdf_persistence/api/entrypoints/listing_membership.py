"""``held_plan``: a listing's membership filters, as what its query reads (listing-queries D-3).

``held_by`` and ``not_held_by`` name collections; the listing's query needs the aggregates they hold.
This is where the two meet, in the API entrypoint: ``persistence/services`` never imports
``collaboration``. Each filter takes one form, from ``Collaboration.member_source`` for the caller and
the same ``deep`` (DEC-5, DEC-6): the join the query reads the members through, or, only where a
collection's ``has_part`` holds a plain literal, the IRIs of ``Collaboration.members``
(listing-query-cost D-1, D-2, OQ-5); no rule is evaluated here and no ``Authorised`` is built by hand.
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
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    MemberJoin,
)


async def held_plan(
    kit: ServiceKit, caller: VerifiedCaller, access: CallerAccess, plan: ListPlan
) -> ListPlan:
    """``plan`` with ``held_join`` or ``held_iris`` set from its ``held_by``, and ``excluded_join`` or
    ``excluded_iris`` from its ``not_held_by``.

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
    held_join, held_iris = await _source(kit, tenant, plan.held_by, deep)
    excluded_join, excluded_iris = await _source(kit, tenant, plan.not_held_by, deep)
    return plan.replaced(
        held_join=held_join,
        held_iris=held_iris,
        excluded_join=excluded_join,
        excluded_iris=excluded_iris,
    )


async def _source(
    kit: ServiceKit, tenant: Authorised, iri: str | None, deep: bool
) -> tuple[MemberJoin | None, list[str] | None]:
    """The join of the collection ``iri``, or the members the caller may read where no join reads it,
    once the caller may read it; neither for no collection."""
    if iri is None:
        return None, None
    checked = await kit.authorise_related(tenant, iri, Action.READ)
    try:
        async with kit.collaboration(checked) as collaboration:
            source = await collaboration.member_source(iri, deep=deep)
    except LookupError as refused:
        raise BadQuery("the service has no collections to filter by") from refused
    if isinstance(source, MemberJoin):
        return source, None
    return None, list(source.member_iris or [])
