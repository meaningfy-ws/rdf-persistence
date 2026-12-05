"""The stores a ``Tenancy`` is wired with: their names, and the check that the wiring is sound (tenant-stores PD-2)."""

from collections.abc import Mapping

from pydantic import ValidationError

from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess, TenantState
from rdf_persistence.persistence.services.store import Store


def checked_stores(
    default: Store,
    others: Mapping[str, Store],
    access_class: type[TenantAccess],
    default_name: str,
) -> dict[str, Store]:
    """Every wired store by name, ``default`` (under ``default_name``) first.

    Raises:
        ValueError: A name is ``default_name`` or one the record's ``store_name`` refuses (the
            generated model decides), or a ``Store`` object is under two names.
    """
    wired = {default_name: default}
    for name, store in others.items():
        if name == default_name:
            raise ValueError(
                f"the store {name!r} is the default store: pass it as the first argument"
            )
        _refuse_bad_store_name(name, access_class)
        twin = next((key for key, other in wired.items() if other is store), None)
        if twin is not None:
            raise ValueError(f"the store {name!r} is the same object as the store {twin!r}")
        wired[name] = store
    return wired


def _refuse_bad_store_name(name: str, access_class: type[TenantAccess]) -> None:
    """Refuse a ``name`` the record's ``store_name`` would refuse; pydantic's validator is the one place that holds the pattern, so it is asked in place of a copy of the regex."""
    # ``model_construct`` skips validation, so the required fields take placeholders: only
    # ``store_name`` is under test.
    probe = access_class.model_construct(
        id="", label="", state=next(iter(TenantState)), database_name=""
    )
    try:
        access_class.__pydantic_validator__.validate_assignment(probe, "store_name", name)
    except ValidationError as error:
        raise ValueError(f"the store name {name!r} is not valid: {error}") from error
