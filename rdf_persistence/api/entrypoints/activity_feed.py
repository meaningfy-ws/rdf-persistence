"""A follower's activities: ``events.services.event_stream`` wired to a ``ServiceKit`` (graphql-read-write D-15).

It says what a caller may read, how its access is read again and by what times the stream runs; what
is sent on the wire is the caller's of this module.
"""

from collections.abc import AsyncIterator, Callable
from datetime import datetime, timedelta
from functools import partial

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import SseSettings
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.discussion.services.comment_visibility import (
    as_told,
    comment_test,
    comments_of,
    named_by,
)
from rdf_persistence.discussion.services.discussion import Discussion
from rdf_persistence.events.services.event_stream import Shown, Signal, event_stream
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_reads import decode_activity
from rdf_persistence.provenance.services.visible_part import visible_part

ActivityFeed = Callable[
    [VerifiedCaller, CallerAccess, str | None], AsyncIterator[Activity | Signal]
]


async def part_shown(
    kit: ServiceKit, caller: VerifiedCaller, access: CallerAccess, activity: Activity
) -> Activity | None:
    """What of ``activity`` the caller is sent, on every surface: the aggregates it may read, a comment
    only where its thread shows it (``as_told``); ``None`` when nothing is left.

    The store is asked only for an activity that tells of what may be a comment (``comments_of``) or
    names an aggregate whose class it does not tell (``named_by``).
    """
    may_read, may_be = kit.readable_by(caller, access), comment_test(kit.view)
    part = visible_part(activity, may_read)
    if part is None:
        return None
    minted = partial(kit.iris.is_aggregate, access.tenant)
    if not comments_of(activity, may_be) and not named_by(activity, may_be, minted):
        return part
    async with kit.checked_session(caller, access) as session:
        discussion = Discussion(
            session,
            view=kit.view,
            policy=kit.policy,
            iris=kit.iris,
            mapper=kit.mapper,
            models=kit.models,
            caller=caller,
            access=access,
        )
        hidden = await discussion._hidden_from_caller([activity])

    def shown(iri: str) -> bool:
        return iri not in hidden and may_read(iri)

    if visible_part(activity, shown) is None:  # so too when it used a hidden comment
        return None
    return visible_part(as_told(activity, hidden), shown)


def activity_feed(kit: ServiceKit, sse: SseSettings, clock: Callable[[], datetime]) -> ActivityFeed:
    """The feed of ``kit``: what a caller, with its access to a tenant, is sent after ``last_event_id``.

    ``sse`` and ``clock`` are as in ``add_events_route``.
    """

    def feed(
        caller: VerifiedCaller, access: CallerAccess, last_event_id: str | None
    ) -> AsyncIterator[Activity | Signal]:
        tenant = access.tenant

        async def refresh() -> Shown:
            return partial(
                part_shown, kit, caller, await kit.gate.check(caller, tenant, tenant, Action.READ)
            )

        return event_stream(
            kit.hub,
            tenant,
            shown=partial(part_shown, kit, caller, access),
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
