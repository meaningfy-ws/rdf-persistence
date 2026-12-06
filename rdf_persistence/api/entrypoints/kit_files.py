"""The kit's removal of an aggregate with the blobs only it names (split-the-api-kit D-2).

``ServiceKit`` keeps ``remove_with_files`` as a delegate. The part reads the kit's public attributes at each call.
"""

from typing import TYPE_CHECKING

from rdf_persistence.api.services import file_removal
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitFiles:
    """What a consumer's route does with an aggregate's blobs; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    async def remove_with_files(
        self,
        tenant: str,
        principal: str,
        iri: str,
        if_version: str,
        *,
        readable: Readable | None = None,
        guard: ScopeGuard | None = None,
    ) -> None:
        """Remove the aggregate ``iri`` at ``if_version`` and delete the blobs only it names in
        ``rp:fileKey``. A blob that cannot be deleted is logged; the sweep removes it later.

        A consumer route that has a caller should pass ``guard(caller, access)`` as ``guard``, as the
        generic delete does: the session then checks the caller's rights, and a delete rule's reader
        hides the aggregates the caller may not read (``None``: system reach).

        A consumer route should pass its collaboration's ``readable_referrers`` as ``readable``, to
        have the referrers the caller may read named when the removal is refused as in use; without
        it the refusal names nobody over HTTP (it counts every referrer as hidden).

        It removes whatever aggregate ``iri`` names and checks no class: with an IRI policy whose
        aggregate template names neither the type nor the path, check the type of what is stored
        there before calling it with an id from a request.

        Raises:
            NotFound: The tenant or the aggregate does not exist.
            Conflict: The aggregate is not at ``if_version``; nothing changed.
        """
        kit = self._kit
        await file_removal.remove_with_files(
            kit.tenancy,
            kit.files,
            tenant,
            Principal(id=principal),
            iri,
            if_version,
            kit.mapper,
            readable=readable,
            guard=guard,
        )
