"""The kit's events: what it publishes after a commit and what the event bus delivers to it (split-the-api-kit D-2).

``ServiceKit`` keeps ``receive`` as a delegate. The part reads the kit's public attributes at each call and
logs through the logger the face gives it (DD-2), so the records stay on the kit's logger.
"""

import logging
from contextlib import AsyncExitStack
from typing import TYPE_CHECKING

from pydantic import ValidationError

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import DatabaseGone, MessageLimitExceeded, NotFound
from rdf_persistence.events.adapters.generated.rp_events_adapters import EventEnvelope
from rdf_persistence.messaging.services.messagebus import MessageBus
from rdf_persistence.persistence.services.decoding import error_text, traceable
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import activity_class_named

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitEvents:
    """Publishes the kit's activities to its bus and hands a received one to it; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit", log: logging.Logger) -> None:
        self._kit = kit
        self._log = log

    async def publish(self, activity: Activity, session: Session) -> None:
        """The sessions' ``on_commit``: hand the activity to the bus, if one is set by now (PD-17), then wake the relay."""
        if self._kit.bus is not None:
            await self._kit.bus.publish(activity, session)
        self._kit.relay.wake()

    async def receive(self, envelope: EventEnvelope, body: bytes) -> None:
        """What the event bus delivers to this deployment: hand another deployment's activity to the bus (PD-10).

        Returning acks the message; what is raised is not acked and comes again at the next start.
        Skipped, logged and acked: a message of this deployment's own origin, one received with no
        bus, one of an unknown class (or of a class that is not an activity) or whose body does not
        validate, one for a tenant this deployment lacks or whose id is no IRI, and one over the
        bus's message limit.

        Raises:
            TenantBehind: The tenant's migration failed at start-up.
            StoreUnavailable: The store does not answer.
        """
        kit = self._kit
        if envelope.origin == kit.settings.deployment:
            self._log.debug(
                "skipped an event this deployment published",
                extra=log_extra(
                    LogContext(step="receive-own-event", activity_class_iri=envelope.activity_class)
                ),
            )
        elif kit.bus is None:
            self._log.debug(
                "skipped an event: the kit has no message bus",
                extra=log_extra(
                    LogContext(step="receive-no-bus", activity_class_iri=envelope.activity_class)
                ),
            )
        elif (activity := self.incoming(envelope, body)) is not None:
            await self.hand_over(envelope.tenant, activity, kit.bus)

    def incoming(self, envelope: EventEnvelope, body: bytes) -> Activity | None:
        """The activity the message carries; None, logged, if its class is unknown here or its body invalid."""
        try:
            cls = activity_class_named(self._kit.view, self._kit.models, envelope.activity_class)
            return cls.model_validate_json(body)
        except (LookupError, ValidationError) as error:
            # no exc_info: a validation error's traceback would print the body's values (PD-8)
            self._log.warning(
                "skipped an event whose class is unknown or whose body is invalid",
                extra=log_extra(
                    LogContext(
                        step="receive-invalid-event",
                        activity_class_iri=envelope.activity_class,
                        event_origin=envelope.origin,
                        error_type=error_type(error),
                        error_detail=error_text(error),
                    )
                ),
            )
            return None

    async def hand_over(self, tenant: str, activity: Activity, bus: MessageBus) -> None:
        """Publish ``activity`` to ``bus`` in a session of the toolkit on ``tenant``, once the store answers."""
        kit = self._kit
        toolkit = kit.tenancy.toolkit.id
        try:
            # only a schema with no application class is a skip (D-6); a LookupError later is a failure
            opening = (
                kit.application_session(toolkit)
                if tenant == kit.tenancy.application
                else kit.session(tenant, toolkit)
            )
        except (LookupError, ValueError) as error:
            self._log.warning(
                "skipped an event whose tenant has no session here",
                exc_info=traceable(error),
                extra=log_extra(
                    LogContext(
                        step="receive-no-session",
                        activity_id=activity.id,
                        tenant_id=tenant,
                        error_type=error_type(error),
                    )
                ),
            )
            return
        try:
            async with AsyncExitStack() as stack:
                try:
                    session = await stack.enter_async_context(opening)
                    # the probe: the database is there, the store answers
                    await session.outbox.is_recorded(activity.id)
                except ValueError as error:  # a tenant that is no IRI (D-19); never the observers'
                    self._log.warning(
                        "skipped an event whose tenant is no IRI",
                        exc_info=traceable(error),
                        extra=log_extra(
                            LogContext(
                                step="receive-invalid-tenant",
                                activity_id=activity.id,
                                tenant_id=tenant,
                                error_type=error_type(error),
                            )
                        ),
                    )
                    return
                await bus.publish(activity, session)
        except (DatabaseGone, NotFound) as error:
            self._log.warning(
                "skipped an event of a tenant this deployment lacks",
                exc_info=traceable(error),
                extra=log_extra(
                    LogContext(
                        step="receive-unknown-tenant",
                        activity_id=activity.id,
                        tenant_id=tenant,
                        error_type=error_type(error),
                    )
                ),
            )
        except MessageLimitExceeded as error:
            self._log.error(
                "an incoming event exceeded the message limit",
                exc_info=traceable(error),
                extra=log_extra(
                    LogContext(
                        step="receive-message-limit",
                        activity_id=activity.id,
                        message_limit=error.limit,
                        error_type=error_type(error),
                    )
                ),
            )
