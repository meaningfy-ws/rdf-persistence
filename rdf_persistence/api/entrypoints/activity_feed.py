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
from rdf_persistence.discussion.services.comment_fields import comment_class
from rdf_persistence.discussion.services.comment_visibility import comment_iris, unseen
from rdf_persistence.discussion.services.discussion import Discussion
from rdf_persistence.events.services.event_stream import Shown, Signal, event_stream
from rdf_persistence.persistence.services.typed_decoding import decode_typed
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_reads import decode_activity
from rdf_persistence.provenance.services.visible_part import visible_part
from rdf_persistence.schema.services import vocabulary as v

ActivityFeed = Callable[
    [VerifiedCaller, CallerAccess, str | None], AsyncIterator[Activity | Signal]
]


async def part_shown(
    kit: ServiceKit, caller: VerifiedCaller, access: CallerAccess, activity: Activity
) -> Activity | None:
    """What of ``activity`` the caller is sent, on every surface: the aggregates it may read, a comment
    only where its thread shows it; ``None`` when nothing is left.

    The store is asked only for an activity that names a comment (``comment_iris``).
    """
    may_read = kit.readable_by(caller, access)
    part = visible_part(activity, may_read)
    if part is None:
        return None
    named = [*(part.generations or ()), *(part.invalidations or ())]
    classes = comment_iris(kit.view, kit.models)
    comments = {change.entity for change in named if change.entity_class in classes}
    if not comments:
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
        model = comment_class(kit.view, kit.models)
        hidden = await unseen(
            session,
            comments,
            decode=partial(decode_typed, kit.mapper, model, v.ANNOTATION),
            thread=discussion.thread,
            may_read=may_read,
        )
    return visible_part(part, lambda iri: iri not in hidden)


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
