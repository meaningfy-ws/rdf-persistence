"""Removing a file aggregate together with the blobs only it names (live-tenant-sweep PD-10)."""

import logging

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import PersistenceError
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.files.domain.generated.rp_files import DeleteFile
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.decoding import traceable
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.provenance.services.activity_ids import new_activity
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.tenancy import Tenancy

log = logging.getLogger(__name__)


async def remove_with_files(
    tenancy: Tenancy,
    files: FileStore,
    tenant: str,
    principal: Principal,
    iri: str,
    if_version: str,
    mapper: Mapper | None = None,
    *,
    readable: Readable | None = None,
    guard: ScopeGuard | None,
) -> Stored:
    """Remove the aggregate ``iri`` at ``if_version``, then delete from the tenant's bucket the blobs
    it named in ``rp:fileKey`` that no other graph names. A blob that cannot be deleted is logged and
    left for the live-tenant sweep. The removal's activity is a ``DeleteFile``, built with ``mapper``;
    without one it is the standard ``Remove``. ``readable`` is what ``Session.remove`` takes: a
    consumer route passes its collaboration's ``readable_referrers`` to have the readable referrers
    of a refused removal named; without it the refusal is unfiltered and names nobody over HTTP.
    ``guard`` is the caller's check, so a delete rule's reader hides what the caller may not read
    (``None``: system reach, said outright); a route passes ``ServiceKit.guard``. Answers the removed
    aggregate as it was read before the removal.

    Raises:
        NotFound: The aggregate has no graph, or the tenant has no access record.
        Conflict: The aggregate is not at ``if_version``; nothing changed.
        InUse: The aggregate is a refusing class and another aggregate still refers to it.
    """
    access, _ = await tenancy.records.get(tenant)
    async with tenancy.tenant_session(tenant, principal, guard=guard) as session:
        found = await session.stored_graph(iri)
        keys = {str(k) for k in found[0].objects(predicate=v.FILE_KEY)}
        served = None
        if mapper is not None:
            served = mapper.served(new_activity(DeleteFile, used_resource=iri))
        # a stale version is refused with nothing changed
        await session.remove(iri, if_version, served=served, readable=readable)
        orphans = keys - await session.named_file_keys(keys)
    for key in sorted(orphans):
        await delete_blob(files, access.database_name, tenant, key, log)
    return found


async def delete_blob(
    files: FileStore, bucket: str, tenant: str, key: str, log: logging.Logger
) -> None:
    """Delete a blob, best effort: a failure is logged to ``log`` and the live-tenant sweep removes it later."""
    try:
        await files.delete(bucket, key)
    except (PersistenceError, ValueError) as error:
        log.warning(
            "a blob could not be deleted; the live-tenant sweep removes it later",
            extra=log_extra(
                LogContext(
                    step="remove-blob-failed",
                    tenant_id=tenant,
                    resource=key,
                    error_type=error_type(error),
                )
            ),
            exc_info=traceable(error),
        )
    else:
        log.info(
            "removed the blob of a removed aggregate",
            extra=log_extra(LogContext(step="remove-blob", tenant_id=tenant, resource=key)),
        )
