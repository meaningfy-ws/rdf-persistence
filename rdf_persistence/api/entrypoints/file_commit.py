"""The ``after_commit`` callbacks of a file commit and how they are called (file-routes-per-class D-8)."""

import inspect
import logging
from collections.abc import Awaitable, Callable

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import FileCommit
from rdf_persistence.api.services.file_hooks import FileHooks
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.persistence.services.decoding import traceable

AfterCommit = Callable[[FileCommit], Awaitable[None] | None]
"""A callback told of a committed file; its failure is logged and changes nothing."""


async def tell_committed(
    hooks: FileHooks, cls: str, commit: FileCommit, log: logging.Logger
) -> None:
    """Call the callbacks of ``cls`` and its ancestors, the most general class's first, each once.

    A callback that raises is logged at ``warning`` (step ``after-commit-failed``) and the next one
    still runs: the file is committed, so nothing is undone.
    """
    for callback in hooks.callbacks_of(cls):
        try:
            result = callback(
                commit.model_copy()
            )  # its own copy: no callback sees another's change
            if inspect.isawaitable(result):
                await result
        except Exception as error:  # noqa: BLE001 -- a consumer's callback may raise anything; the file is committed
            log.warning(
                "after_commit callback failed",
                exc_info=traceable(error),
                extra=log_extra(
                    LogContext(
                        step="after-commit-failed",
                        tenant_id=commit.tenant,
                        resource=commit.aggregate,
                        error_type=error_type(error),
                    )
                ),
            )
