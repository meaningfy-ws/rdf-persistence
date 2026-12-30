"""The start-up release of the unreadable assignees, tenant by tenant (assignee-release-hardening)."""

import logging
from collections.abc import Awaitable, Callable

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.persistence.services.decoding import traceable
from rdf_persistence.tenancy.services.tenancy import Tenancy

log = logging.getLogger(__name__)


async def release_everywhere(
    tenancy: Tenancy,
    caller: VerifiedCaller,
    release: Callable[[str, VerifiedCaller], Awaitable[None]],
) -> None:
    """Call ``release(tenant, caller)`` for each active tenant not set aside, in IRI order.

    A tenant whose release fails is logged at ERROR and the next one goes on; a listing of the
    tenants that fails is logged at ERROR too; it never raises.
    """
    try:
        summaries = await tenancy.records.tenants()
    except Exception as error:  # the start-up goes on without the release
        log.error(
            "could not list the tenants to release their assignees",
            exc_info=traceable(error),
            extra=log_extra(
                LogContext(step="release-assignees-at-start-up", error_type=error_type(error))
            ),
        )
        return
    for summary in summaries:
        if summary.state == TenantState.ACTIVE and summary.id not in tenancy.behind:
            await _release_one(summary.id, caller, release)


async def release_after_grants(
    tenant: str,
    caller: VerifiedCaller,
    release: Callable[[str, VerifiedCaller], Awaitable[None]],
) -> None:
    """Call ``release(tenant, caller)`` after a change of grants; a failure is logged at ERROR, never raised.

    The grants changed and stay (assignee-release-hardening D-1); the next change finishes the release.
    """
    try:
        await release(tenant, caller)
    except Exception as error:
        log.error(
            "could not release the assignees after a change of grants",
            exc_info=traceable(error),
            extra=log_extra(
                LogContext(
                    step="release-assignees-after-grants",
                    tenant_id=tenant,
                    error_type=error_type(error),
                )
            ),
        )


async def _release_one(
    tenant: str,
    caller: VerifiedCaller,
    release: Callable[[str, VerifiedCaller], Awaitable[None]],
) -> None:
    try:
        await release(tenant, caller)
    except Exception as error:  # one tenant must not stop the others
        log.error(
            "could not release the assignees at start-up",
            exc_info=traceable(error),
            extra=log_extra(
                LogContext(
                    step="release-assignees-at-start-up",
                    tenant_id=tenant,
                    error_type=error_type(error),
                )
            ),
        )
