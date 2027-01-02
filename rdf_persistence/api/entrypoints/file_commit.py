"""The ``after_commit`` and ``after_removal`` callbacks of a file commit and how they are called (file-routes-per-class D-8, file-hooks D-4)."""

import inspect
import logging
from collections.abc import Awaitable, Callable, Iterable

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import FileCommit
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.persistence.services.decoding import traceable

AfterCommit = Callable[[FileCommit], Awaitable[None] | None]
"""A callback told of a committed file; its failure is logged and changes nothing."""


async def tell_committed(
    callbacks: Iterable[Callable[[FileCommit], object]], commit: FileCommit, log: logging.Logger
) -> None:
    """Call each of ``callbacks`` once with ``commit``, in their order.

    A callback that raises is logged at ``warning`` (step ``after-commit-failed``) and the next one
    still runs: the change is committed, so nothing is undone.
    """
    for callback in callbacks:
        try:
            # its own copy, ``previous`` included: no callback sees another's change
            result = callback(commit.model_copy(deep=True))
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
