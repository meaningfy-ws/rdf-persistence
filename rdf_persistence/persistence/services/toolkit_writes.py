"""What the toolkit's own writes share: the IRI of what it mints and the trusted block of a verb (enforcement-in-the-core D-6).

A verb (comment, transition, assign) decides on its own rule, then writes in a block its caller's guard
trusts; a session with no guard is system reach and has no block.
"""

from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import AbstractContextManager, asynccontextmanager, nullcontext
from functools import wraps
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.provenance.services.provenance import Served
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import iri_type_of


def mint_iri(cls: ClassDefinition, iris: Iris, tenant: str) -> str:
    """A fresh aggregate IRI in ``tenant`` for the toolkit-written class ``cls``, from its ``rp_path`` and type.

    Raises:
        LookupError: ``cls`` has no ``rp_path``.
    """
    path = annotation_text(cls, RpAnnotation.RP_PATH)
    if path is None:
        raise LookupError(f"the class {cls.name} has no rp_path")
    return str(iris.mint_aggregate(tenant, iri_type_of(cls), path))


def trusted(session: Session, verb: str) -> AbstractContextManager[None]:
    """The block named ``verb`` of the session's guard, or none for a session with no guard."""
    guard = session.guard
    return nullcontext() if guard is None else guard.trusted(verb)


def in_system_reach[**P, R](
    method: Callable[P, Coroutine[Any, Any, R]],
) -> Callable[P, Coroutine[Any, Any, R]]:
    """Run the async ``method(self, session, ...)`` in the trusted block of its session: a write rule or
    validator judges integrity, so its reads see what they saw before the caller's guard (DD-31)."""

    @wraps(method)
    async def run(*args: P.args, **kwargs: P.kwargs) -> R:
        with trusted(args[1], "write-rule"):  # type: ignore[arg-type]  # -- args[1] is the session; P.args cannot say so
            return await method(*args, **kwargs)

    return run


@asynccontextmanager
async def trusted_transaction(
    session: Session, verb: str, *, served: Served
) -> AsyncIterator[Transaction]:
    """A transaction of ``session`` that commits, for the toolkit's verb ``verb``, in its trusted block."""
    with trusted(session, verb):
        async with session.transaction(served=served) as transaction:
            yield transaction
