"""The start-up ``install_service`` hangs on the app's lifespan: the route checks, the databases, the sweep and the relay (PD-9)."""

import asyncio
from collections.abc import AsyncIterator, Collection, Sequence
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from starlette.routing import BaseRoute

from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_assembly import lift_fixed_routes
from rdf_persistence.api.entrypoints.route_checks import refuse_shadowed
from rdf_persistence.tenancy.services.grant_report import report_grants
from rdf_persistence.tenancy.services.iri_policy_guard import guard_iri_policy
from rdf_persistence.tenancy.services.migration_runner import migrate_shared, migrate_tenants
from rdf_persistence.tenancy.services.sweep import sweep

LIFESPAN_STARTED = "rp_lifespan_started"
"""The ``app.state`` attribute that is true while the lifespan the toolkit installs runs (PD-3)."""


def _run_at_startup(
    app: FastAPI,
    kit: ServiceKit,
    ours: Sequence[BaseRoute],
    file_routes: Collection[tuple[str, str]] = (),
) -> None:
    """Make the app's lifespan refuse a shadowed route, create the system database, guard the IRI policy, create the application database, migrate the shared databases, sweep and migrate the tenants (PD-9), then run the app's own.

    ``file_routes`` are the ``(method, full path)`` of the file routes among ``ours``: a shadowed one
    is refused with the hint to decline its class.
    """
    inner = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(scope_app: FastAPI) -> AsyncIterator[Any]:
        refuse_shadowed(app.router.routes, ours, file_routes)
        lift_fixed_routes(app.router.routes, ours)
        await kit.tenancy.ensure_system_database()
        await guard_iri_policy(kit.store, kit.tenancy, kit.settings)
        await kit.tenancy.ensure_application_database()
        regranted = await migrate_shared(kit.tenancy, kit.store, kit.chains)
        await report_grants(kit.tenancy, kit.policy.rules)
        await sweep(kit.tenancy, kit.store, kit.files, kit.settings)
        await migrate_tenants(kit.tenancy, kit.store, kit.chains)
        if regranted:
            await kit.release_assignees_everywhere()
        if kit.event_bus is not None:
            await kit.event_bus.start(kit.receive)
        relay = asyncio.create_task(kit.relay.run())
        try:
            async with inner(scope_app) as state:
                setattr(scope_app.state, LIFESPAN_STARTED, True)
                yield state
        finally:
            setattr(scope_app.state, LIFESPAN_STARTED, False)
            relay.cancel()
            await asyncio.gather(relay, return_exceptions=True)
            if kit.event_bus is not None:
                await kit.event_bus.close()

    app.router.lifespan_context = lifespan
