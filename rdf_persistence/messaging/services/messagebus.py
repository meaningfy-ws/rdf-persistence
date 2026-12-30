"""An in-process message bus in the Cosmic Python style (message-bus PD-13).

A command (an ``Activity`` subclass) goes to the handler of its nearest class; after a commit the
completed activity goes to the observers of its class and of every ancestor. A handler or observer gets
a ``Work``: the session, the collaboration, a unit of work, and ``send`` to queue a command. Delivery
is in process and at most once. This module sits above the collaboration layers, which never import it.
"""

import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra, traced
from rdf_persistence.core.domain.exceptions import InvalidBody, MessageLimitExceeded
from rdf_persistence.discussion.domain.generated.rp_discussion import PostComment, PostReply
from rdf_persistence.messaging.services.binding import bind
from rdf_persistence.messaging.services.binding import name_of as _name
from rdf_persistence.messaging.services.bus_work import Run, Work, current_run, publish_depth
from rdf_persistence.persistence.services.decoding import traceable
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.toolkit_writes import trusted
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_ids import new_activity
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition

log = logging.getLogger(__name__)

Handler = Callable[[Activity, "Work"], Awaitable[object]]
Observer = Callable[[Activity, "Work"], Awaitable[None]]


def command[A: Activity](cls: type[A], **slots: Any) -> A:
    """A command of ``cls`` with a provisional ``urn:uuid:`` id.

    The commit that serves it places the id under the IRI policy's ``activity_template`` (the same
    UUID); a handler that stores the id reads it from ``Session.outbox.activity_iri``.
    """
    return new_activity(cls, **slots)


def _refuse_filled(command: Activity) -> None:
    for slot in sorted(v.TOOLKIT_FILLED):
        if getattr(command, slot, None) not in (None, []):
            raise InvalidBody(f"{slot} is filled by the toolkit: a command does not set it")


class MessageBus:
    """Dispatches commands to handlers (``handle``) and committed activities to observers (``publish``).

    ``limits.max_messages`` bounds one run (a fresh ``LimitSettings`` unless given).
    """

    def __init__(
        self,
        commands: Mapping[type[Activity], Handler],
        observers: Mapping[type[Activity], Sequence[Observer]],
        *,
        limits: LimitSettings | None = None,
        mapper: Mapper | None = None,
    ) -> None:
        for key in (*commands, *observers):
            if not (isinstance(key, type) and issubclass(key, Activity)):
                raise ValueError(f"{key!r} is not an Activity subclass")
        self._commands = dict(commands)
        self._observers = {cls: list(each) for cls, each in observers.items()}
        self._limit = (limits or LimitSettings()).max_messages
        self._mapper = mapper

    async def handle(self, command: Activity, collaboration: Collaboration) -> object:
        """Run ``command``'s handler, then the commands it queued; return the handler's result.

        A call made while another runs in the same context joins its count and its queue.
        """
        run = current_run.get()
        if run is not None and not run.closed:
            return await self._start(run, command, collaboration)
        run = Run()
        token = current_run.set(run)
        try:
            result = await self._start(run, command, collaboration)
            while run.queue:
                queued, under = run.queue.pop(0)
                try:
                    await self._start(run, queued, under)
                except MessageLimitExceeded:
                    raise
                except Exception as error:
                    log.error(
                        "a queued command failed",
                        exc_info=traceable(error),
                        extra=log_extra(
                            LogContext(
                                step="bus-queued-failed",
                                activity_class=type(queued).__name__,
                                activity_id=queued.id,
                                error_type=error_type(error),
                            )
                        ),
                    )
            return result
        finally:
            run.closed = True
            current_run.reset(token)

    async def _start(self, run: Run, command: Activity, collaboration: Collaboration) -> object:
        run.started += 1
        if run.started > self._limit:
            raise MessageLimitExceeded(self._limit, f"{type(command).__name__} {command.id}")
        if not any(c is collaboration for c in run.collaborations):
            run.collaborations.append(collaboration)
        _refuse_filled(command)
        handler = self._handler_of(command)
        served = self._mapper.served(command) if self._mapper is not None else None
        work = Work(
            collaboration.session,
            collaboration,
            served=served,
            mapper=self._mapper,
            run=run,
        )
        context = LogContext(
            step="bus-handle", activity_class=type(command).__name__, activity_id=command.id
        )
        with traced("rp.bus.handle", context):
            return await handler(command, work)

    def _handler_of(self, command: Activity) -> Handler:
        """The handler of the nearest class of ``command`` that has one."""
        handler = next(
            (self._commands[cls] for cls in type(command).__mro__ if cls in self._commands), None
        )
        if handler is None:
            raise LookupError(f"no handler for {type(command).__name__}")
        return handler

    def _work_of(self, session: Session) -> Work:
        """The work of an observer: the collaboration of the run that is open for ``session``, if any."""
        run = current_run.get()
        if run is not None and run.closed:
            run = None
        return Work(session, run.of_session(session) if run else None, mapper=self._mapper, run=run)

    async def publish(self, activity: Activity, session: Session) -> None:
        """Call the observers of the activity's classes, nearest first (the session's ``on_commit``).

        An observer's error is logged and the rest run; ``MessageLimitExceeded`` is not swallowed.
        Each runs in ``trusted("observe")`` of the session's guard, so it keeps today's reach.
        """
        depth = publish_depth.get()
        if depth >= self._limit:
            raise MessageLimitExceeded(self._limit)
        work = self._work_of(session)
        token = publish_depth.set(depth + 1)
        try:
            for cls in type(activity).__mro__:
                for observer in self._observers.get(cls, ()):
                    await _observe(observer, activity, work, session)
        finally:
            publish_depth.reset(token)


async def _observe(observer: Observer, activity: Activity, work: Work, session: Session) -> None:
    """Call one observer; its error is logged, ``MessageLimitExceeded`` is not swallowed."""
    try:
        context = LogContext(
            step="bus-observe",
            observer_name=_name(observer),
            activity_class=type(activity).__name__,
            activity_id=activity.id,
        )
        with traced("rp.bus.observe", context), trusted(session, "observe"):
            await observer(activity.model_copy(deep=True), work)
    except MessageLimitExceeded:
        raise
    except Exception as error:
        log.error(
            "an observer failed",
            exc_info=traceable(error),
            extra=log_extra(
                LogContext(
                    step="bus-observer-failed",
                    observer_name=_name(observer),
                    activity_class=type(activity).__name__,
                    activity_id=activity.id,
                    error_type=error_type(error),
                )
            ),
        )


async def _transition(cmd: Activity, work: Work) -> str:
    """The toolkit's handler of ``Transition`` and of every command class that extends it (PD-15).

    Raises:
        InvalidBody: The command names no state or no version.
    """
    assert isinstance(cmd, Transition), "registered for Transition only"
    assert work.collaboration is not None, "a handler always has the caller's collaboration"
    if cmd.to_state is None or cmd.expected_version is None:
        raise InvalidBody("a transition command names to_state and expected_version")
    return await work.collaboration.transition(
        cmd.used_resource,
        cmd.to_state,
        if_version=cmd.expected_version,
        comment=cmd.body_value,
        command=cmd,
    )


async def _comment(cmd: Activity, work: Work) -> str:
    """The toolkit's handler of ``PostComment`` and ``PostReply`` (PD-15): the IRI of the comment."""
    assert isinstance(cmd, PostComment), "registered for PostComment and PostReply only"
    assert work.collaboration is not None, "a handler always has the caller's collaboration"
    return await work.collaboration.comment(
        cmd.used_resource,
        cmd.body_value or "",
        audience=cmd.comment_audience or (),
        references=cmd.comment_references or (),
        reply_to=cmd.replies_to if isinstance(cmd, PostReply) else None,
        command=cmd,
    )


def bootstrap(
    *,
    commands: Mapping[type[Activity], Callable[..., Awaitable[object]]] | None = None,
    observers: Mapping[type[Activity], Sequence[Callable[..., Awaitable[None]]]] | None = None,
    limits: LimitSettings | None = None,
    mapper: Mapper | None = None,
    **dependencies: Any,
) -> MessageBus:
    """A bus with the toolkit's ``Transition``, ``PostComment`` and ``PostReply`` handlers (each unless
    ``commands`` names its class; there is none for ``DeleteFile``) and the handlers
    and observers given, each with the ``dependencies`` its parameters name bound (PD-14).

    Raises:
        ValueError: A dependency that no handler or observer names, or what ``MessageBus`` refuses.
    """
    used: set[str] = set()
    handlers: dict[type[Activity], Callable[..., Awaitable[object]]] = {
        Transition: _transition,
        PostComment: _comment,
        PostReply: _comment,
        **(commands or {}),
    }
    bound_commands = {cls: bind(h, dependencies, used) for cls, h in handlers.items()}
    bound_observers = {
        cls: [bind(o, dependencies, used) for o in each] for cls, each in (observers or {}).items()
    }
    if unused := sorted(set(dependencies) - used):
        raise ValueError(f"no handler or observer names the dependency {', '.join(unused)}")
    return MessageBus(bound_commands, bound_observers, limits=limits, mapper=mapper)
