"""The kit's in-process write of several aggregates in one transaction (split-the-api-kit DD-23).

``ServiceKit`` keeps the public name as a delegate. The part reads the kit's public attributes at each call.
"""

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.generated.rp_persistence_services import PlannedWrite
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitWrites:
    """The write a consumer's code makes through the kit, as the transaction route makes it; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    async def write_all(
        self, checked: Authorised, writes: Sequence[PlannedWrite]
    ) -> list[PlannedWrite]:
        """Apply ``writes`` in one transaction, all or nothing, for the caller of ``checked``: the in-process twin of ``POST .../rp-transactions``.

        Each write is a ``PlannedWrite``: ``planned_method`` (``POST`` creates, ``PUT`` replaces,
        ``DELETE`` deletes), ``planned_rp_path`` (the path the class is served at), ``planned_iri``
        (the aggregate's IRI for a ``PUT`` and a ``DELETE``; none for a ``POST``, which mints it),
        ``planned_version`` (the stored version a ``PUT`` or a ``DELETE`` expects, the value of
        the route's ``If-Match``) and ``planned_body`` (a ``POST`` or a ``PUT``: the JSON text of the
        body, as the routes take it; none for a ``DELETE``). ``planned_media_type`` names the body's
        form, JSON when left out.

        The write transformers and the aggregate validators run on each write, and the caller's
        session checks its access, as on the routes. A class the service alone writes (a stored
        file's class and its subclasses, D-9) is refused before anything is written, as the route
        refuses it. Unlike the route, this checks no permission per operation beforehand: the
        session's guard decides access, and a path no aggregate is served at is a ``KeyError``.

        ``checked`` is the answer of ``require`` or ``require_principal``. The answer holds the
        writes with ``planned_iri`` set and ``planned_version`` the new version (none for a delete).

        Raises:
            InvalidBody: An operation is on a class the service alone writes, a body is not valid
                for its class, a validator refuses it, or a create
                names parts, or a replace names a part the aggregate does not store.
            NotFound: A replaced or deleted aggregate has no graph, or is not of its class.
            Forbidden: The caller's rights do not cover a write.
            Conflict: (or ``KeyConflict``, ``InUse``, ``Refused``) a version changed, or a guard
                or rule refuses; nothing changed.
        """
        kit = self._kit
        stored_file = stored_file_class(kit.view)
        for write in writes:
            cls = kit.documents.aggregates.get(write.planned_rp_path)
            if cls is not None and is_service_written(kit.view, cls, stored_file=stored_file):
                raise InvalidBody(
                    f"{write.planned_rp_path} is not written through the generic routes"
                )
        return await write_planned(
            kit, checked, kit.caller_of(checked), list(writes), at=lambda _: None
        )


async def write_planned(
    kit: "ServiceKit",
    authorised: Authorised,
    caller: VerifiedCaller,
    planned: list[PlannedWrite],
    *,
    at: Callable[[int | None], None],
) -> list[PlannedWrite]:
    """The one place a batch is written: the caller's session, guard and referrer reads, then ``write_all`` (D-12).

    The transaction route and ``KitWrites.write_all`` both end here; ``at`` names the operation being written.
    """
    access = authorised.caller_access
    async with kit.collaboration(authorised) as c:
        return await kit.aggregates.write_all(
            access.tenant,
            Principal(id=caller.principal),
            planned,
            at=at,
            guard=kit.guard(caller, access),
            readable=c.readable_referrers,
        )
