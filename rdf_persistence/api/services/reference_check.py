"""The check of the references in a write body, inside the transaction that writes it (#932).

A value of a slot that refers to a tenant aggregate must name an aggregate the commit leaves, of the
slot's range class or a class derived from it: stored or written by the same commit, in any order,
and not removed by it. The check is one batched read for all the values it is given, run in the
caller's guarded session, so an aggregate the caller may not read looks as missing as one that is
not stored or is of another class: the same refusal, the same text, and no way to tell them apart.
A slot whose range is the tenant root takes the tenant's own IRI only, which needs no read.
"""

from collections.abc import Callable, Iterable, Sequence

from rdf_persistence.api.services.document_scope import Reference
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.persistence.services.transaction import Transaction


def refusal(reference: Reference) -> InvalidBody:
    """The refusal of ``reference``, whatever the cause: it names the slot and the value, never why."""
    return InvalidBody(
        f"{reference.key} names {reference.value}, "
        f"which is no {reference.slot.range_name} this tenant holds"
    )


def first_of(unmet: Sequence[Reference]) -> Reference:
    """The reference a refusal names: the first by slot key, then value, whatever the order of the body."""
    return min(unmet, key=lambda r: (r.key, r.value))


async def unmet_references(
    transaction: Transaction, tenant: str, references: Iterable[Reference]
) -> list[Reference]:
    """The ``references`` whose value is no aggregate of its slot's class that ``transaction`` leaves.

    ``tenant`` is the tenant's IRI. One read of the store for all the distinct values, none when
    each is the tenant root or is written by ``transaction``.
    """
    references = list(references)
    to_read = list(dict.fromkeys(r.value for r in references if not r.slot.tenant_root))
    left = await transaction.types_as_left(to_read)
    return [
        r
        for r in references
        if (
            r.value != tenant
            if r.slot.tenant_root
            else not r.slot.accepted & left.get(r.value, set())
        )
    ]


async def require_references(
    transaction: Transaction, tenant: str, references: Iterable[Reference]
) -> None:
    """Refuse the first of ``references`` that ``unmet_references`` finds.

    Raises:
        InvalidBody: Naming the slot; the same text for a missing, another-class and unreadable target.
    """
    if unmet := await unmet_references(transaction, tenant, references):
        raise refusal(first_of(unmet))


async def require_batch_references(
    transaction: Transaction,
    tenant: str,
    writes: Sequence[tuple[int, Sequence[Reference]]],
    at: Callable[[int | None], None],
) -> None:
    """``require_references`` for the ``(index, references)`` of the writes of a batch, by one read.

    The refusal names the first write whose reference fails: ``at(index)`` is called before it raises.

    Raises:
        InvalidBody: As ``require_references``.
    """
    unmet = await unmet_references(transaction, tenant, (r for _, refs in writes for r in refs))
    for index, references in writes:
        if failing := [r for r in references if r in unmet]:
            at(index)
            raise refusal(first_of(failing))
