"""Access helpers for tests: forbid a principal an action through the kit's public API (DEC-6, D-3)."""

from typing import Protocol

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.tenancy.services.tenancy import Tenancy


class _Kit(Protocol):
    """What ``prohibit`` reads of a ``ServiceKit``; typed here so the testkit never imports ``api`` (D-3)."""

    @property
    def tenancy(self) -> Tenancy: ...

    @property
    def iris(self) -> Iris: ...

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str: ...


async def prohibit(
    kit: _Kit,
    tenant: str,
    principal: str,
    target: str,
    action: Action = Action.READ,
) -> str:
    """Forbid ``principal`` ``action`` on ``target``, keeping every grant and prohibition; answers the version.

    ``target`` is the tenant itself or an aggregate of it; an aggregate is forbidden through its
    graph IRI. A prohibition already in the record is not written again, and the record's version
    is answered. The write goes through ``kit.set_grants``, as the toolkit.

    Raises:
        NotFound: The tenant has no access record.
        ValueError: ``target`` is neither the tenant nor one of its aggregates; nothing changed.
    """
    record, version = await kit.tenancy.records.get(tenant)
    ban = Prohibition(assignee=principal, target=_scope(kit, tenant, target), action=action)
    held = [*(record.prohibitions or [])]
    if ban in held:
        return version
    grants = GrantSet(grants=record.grants, prohibitions=[*held, ban])
    return await kit.set_grants(tenant, grants, version, kit.tenancy.toolkit)


def _scope(kit: _Kit, tenant: str, target: str) -> str:
    """The tenant, or the graph IRI of one of its aggregates; ``ValueError`` for anything else."""
    if target == tenant:
        return tenant
    if kit.iris.is_aggregate(tenant, target):
        return str(graph_iri(target))
    raise ValueError(f"{target!r} is neither the tenant {tenant!r} nor one of its aggregates")
