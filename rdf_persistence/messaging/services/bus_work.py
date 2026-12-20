"""What a handler or an observer works with, and the run it belongs to (message-bus PD-13)."""

from contextvars import ContextVar

from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import Served


class Run:
    """One running ``handle``: the collaborations it serves, the commands it started and the queue it
    still owes, each command with the collaboration it was sent under. ``closed`` once it returned."""

    def __init__(self) -> None:
        self.collaborations: list[Collaboration] = []
        self.started = 0
        self.queue: list[tuple[Activity, Collaboration]] = []
        self.closed = False

    def of_session(self, session: Session) -> Collaboration | None:
        """The collaboration of this run that writes through ``session``, if any."""
        return next((c for c in self.collaborations if c.session is session), None)


current_run: ContextVar[Run | None] = ContextVar("message_bus_run", default=None)
publish_depth: ContextVar[int] = ContextVar("message_bus_publish_depth", default=0)


class Work:
    """What a handler or an observer works with: ``session`` and ``unit_of_work()`` are the caller's
    checked session when the kit opened it with a guard. A handler's ``served`` is its command's ``Served``."""

    def __init__(
        self,
        session: Session,
        collaboration: Collaboration | None,
        *,
        served: Served | None = None,
        mapper: Mapper | None = None,
        run: Run | None = None,
    ) -> None:
        self.session = session
        self.collaboration = collaboration  # None for a commit made outside ``handle``
        self.served = served
        self._mapper = mapper
        self._run = run

    def unit_of_work(self) -> UnitOfWork:
        """A unit of work on the session, with the bus's mapper (``RuntimeError`` if it has none)."""
        if self._mapper is None:
            raise RuntimeError("the bus has no mapper: build it with MessageBus(..., mapper=...)")
        return UnitOfWork(self.session, self._mapper, served=self.served)

    async def send(self, command: Activity) -> None:
        """Queue ``command``; ``handle`` runs it after the current one. ``RuntimeError`` outside ``handle``."""
        if self._run is None or self.collaboration is None:
            raise RuntimeError(
                "send needs a running handle: there is no collaboration to run it with"
            )
        if self._run.closed:
            raise RuntimeError("the handle that gave this work has finished: send queues nothing")
        self._run.queue.append((command, self.collaboration))
