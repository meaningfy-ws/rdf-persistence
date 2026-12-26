"""A follower's activities: ``events.services.event_stream`` wired to a ``ServiceKit`` (graphql-read-write D-15).

It says what a caller may read, how its access is read again and by what times the stream runs; what
is sent on the wire is the caller's of this module.
"""

from collections.abc import AsyncIterator, Callable
from datetime import datetime, timedelta

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import SseSettings
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.events.services.event_stream import MayRead, Signal, event_stream
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_reads import decode_activity

ActivityFeed = Callable[
    [VerifiedCaller, CallerAccess, str | None], AsyncIterator[Activity | Signal]
]


def activity_feed(kit: ServiceKit, sse: SseSettings, clock: Callable[[], datetime]) -> ActivityFeed:
    """The feed of ``kit``: what a caller, with its access to a tenant, is sent after ``last_event_id``.

    ``sse`` and ``clock`` are as in ``add_events_route``.
    """

    def feed(
        caller: VerifiedCaller, access: CallerAccess, last_event_id: str | None
    ) -> AsyncIterator[Activity | Signal]:
        tenant = access.tenant

        def readable_by(held: CallerAccess) -> MayRead:
            return lambda iri: kit.policy.may(caller, held, iri, Action.READ)

        async def refresh() -> MayRead:
            return readable_by(await kit.gate.check(caller, tenant, tenant, Action.READ))

        return event_stream(
            kit.hub,
            tenant,
            may_read=readable_by(access),
            refresh=refresh,
            open_session=lambda: kit.checked_session(caller, access),
            decode=lambda iri, graph: decode_activity(kit.view, kit.models, kit.mapper, iri, graph),
            last_event_id=last_event_id,
            window=timedelta(seconds=sse.resume_window_seconds),
            access_ttl=timedelta(seconds=sse.access_ttl_seconds),
            keep_alive=sse.keep_alive_seconds,
            max_lifetime=timedelta(seconds=sse.max_lifetime_seconds),
            clock=clock,
            is_activity=lambda text: kit.iris.is_activity(tenant, text),
        )

    return feed
