"""The tenant-dump routes: a tenant dumped into an archive, and an archive restored as a new tenant (split-the-api-kit D-7, D-10).

Both go through a ``SpooledTemporaryFile`` of 16 MiB, which keeps the memory of a dump or a restore at
that size however large the archive is; what passes it goes to local disk on the event loop (RISK-11).
The routes reach the library only through the kit.
"""

from collections.abc import AsyncIterator
from contextlib import closing
from http import HTTPMethod, HTTPStatus
from tempfile import SpooledTemporaryFile
from typing import Any, BinaryIO, cast

import anyio.to_thread
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.need import ADMINISTER_TENANT, Need, Scope
from rdf_persistence.api.entrypoints.responses import model_response
from rdf_persistence.api.entrypoints.router import _last_segment
from rdf_persistence.api.entrypoints.tenant_openapi import CONTENT_DISPOSITION, TenantOpenApi
from rdf_persistence.api.entrypoints.tenant_routes import require_wired_store
from rdf_persistence.core.domain.exceptions import PayloadTooLarge
from rdf_persistence.core.domain.media import GZIP

SPOOL_BYTES = 16 * 1024 * 1024
"""What a dump or a restore holds in memory; the rest of an archive goes to a temporary file."""
CHUNK_BYTES = 64 * 1024
RESTORE = Need(Scope.TENANT_RESTORE, extra=", checked before the body is read")


def _spool() -> BinaryIO:
    """A buffer that holds ``SPOOL_BYTES`` in memory and the rest on disk; the caller closes it."""
    return cast(BinaryIO, SpooledTemporaryFile(max_size=SPOOL_BYTES))


async def _chunks(buffer: BinaryIO) -> AsyncIterator[bytes]:
    """The archive in ``buffer``, read in a thread a chunk at a time; ``buffer`` is closed when the stream ends or is dropped."""
    try:
        while chunk := await anyio.to_thread.run_sync(buffer.read, CHUNK_BYTES):
            yield chunk
    finally:
        buffer.close()


class TenantDumpApi:
    """The dump and restore routes of the tenants."""

    def __init__(self, kit: ServiceKit) -> None:
        self._kit = kit

    async def dump(self, t: str, access: CallerAccess) -> Response:
        """The archive of the tenant ``access`` names, as a download.

        Raises:
            Conflict: The tenant is being deleted; nothing is sent.
        """
        buffer = _spool()
        try:
            await self._kit.dump_tenant(access.tenant, buffer)
            buffer.seek(0)
        except BaseException:
            buffer.close()
            raise
        return StreamingResponse(
            _chunks(buffer),
            media_type=GZIP,
            headers={CONTENT_DISPOSITION: f'attachment; filename="{t}.tar.gz"'},
        )

    async def restore(
        self, request: Request, caller: VerifiedCaller, store: str | None
    ) -> Response:
        """The tenant the archive in the body holds, restored as a new one with the caller as its creator.

        The store is checked before a byte is read; the body is copied to a buffer, counted, and
        refused once its compressed bytes pass ``max_restore_bytes``; ``restore_tenant`` bounds
        the decompressed archive and leaves no tenant when it refuses.

        Raises:
            InvalidBody: ``store`` is not wired, or the body is not a dump this service can restore.
            PayloadTooLarge: The body is larger than ``max_restore_bytes``.
        """
        kit = self._kit
        if store is not None:
            require_wired_store(kit, store)
        chosen: dict[str, Any] = {} if store is None else {"store": store}
        with closing(_spool()) as buffer:
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > kit.max_restore_bytes:
                    raise PayloadTooLarge(
                        f"a restore body holds at most {kit.max_restore_bytes} bytes"
                    )
                buffer.write(chunk)
            buffer.seek(0)
            summary = await kit.restore_tenant(buffer, caller.principal, **chosen)
        location = f"{request.url.path.rsplit('/', 1)[0]}/{_last_segment(summary.id)}"
        return model_response(summary, status=HTTPStatus.CREATED, location=location)


def add_tenant_dump_routes(router: APIRouter, kit: ServiceKit, gate: Gate) -> None:
    """``GET /{tenant_segment}/{t}/dump`` and ``POST /{tenant_segment}/restore`` (family ``tenant-dump``)."""
    api = TenantDumpApi(kit)
    segment = kit.settings.tenant_segment
    may_administer = Depends(gate.need(ADMINISTER_TENANT))
    may_restore = Depends(gate.need(RESTORE))

    async def dump(t: str, access: CallerAccess = may_administer) -> Response:
        return await api.dump(t, access)

    async def restore(request: Request, caller: VerifiedCaller = may_restore) -> Response:
        # ``store`` is documented by ``TenantOpenApi.restore``, not declared here, as the paging parameters are
        return await api.restore(request, caller, request.query_params.get("store"))

    docs = TenantOpenApi(kit.documents.tenant_root)
    docs.dump(ADMINISTER_TENANT).add_to(router, f"/{segment}/{{t}}/dump", HTTPMethod.GET, dump)
    docs.restore(RESTORE).add_to(router, f"/{segment}/restore", HTTPMethod.POST, restore)
