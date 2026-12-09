"""Which store holds a tenant's database: the wired stores and the cache of each tenant's store name (split-the-themes D-3)."""

from collections.abc import Mapping

from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.core.domain.exceptions import StoreNotWired
from rdf_persistence.persistence.services.store import Store

# the store of the system database; a record never names it (tenant-stores PD-2)
DEFAULT_STORE = "default"


def store_name_in(record: TenantAccess) -> str:
    """The name of the store ``record`` routes its tenant to: its ``store_name``, else ``default`` (PD-2)."""
    return record.store_name or DEFAULT_STORE


class TenantRouting:
    """The wired stores by name, and the store name of each tenant seen so far (PD-4; a tenant never moves)."""

    def __init__(self, stores: Mapping[str, Store]) -> None:
        """``stores`` are the checked ones (``checked_stores``), the ``default`` one first."""
        self._stores = dict(stores)
        self._names: dict[str, str] = {}

    def stores(self) -> dict[str, Store]:
        """Every wired store by name, the ``default`` one first."""
        return dict(self._stores)

    def known_name(self, tenant: str) -> str | None:
        """The cached name of the store that holds ``tenant``'s database; None when not seen yet."""
        return self._names.get(tenant)

    def wired(self, name: str) -> Store:
        """The wired store ``name``.

        Raises:
            StoreNotWired: No store of that name is wired.
        """
        if name not in self._stores:
            raise StoreNotWired(f"the store {name!r} is not wired: {sorted(self._stores)}")
        return self._stores[name]

    def remember(self, tenant: str, name: str) -> None:
        """Cache the store name of ``tenant``."""
        self._names[tenant] = name

    def forget(self, tenant: str) -> None:
        """Drop the cached store name of ``tenant``, if any."""
        self._names.pop(tenant, None)
