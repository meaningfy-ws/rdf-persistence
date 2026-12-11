"""The check of the references in a write body, inside the transaction that writes it (#932).

A value of a slot that refers to a tenant aggregate must name an aggregate the commit leaves, of the
slot's range class or a class derived from it: stored or written by the same commit, in any order,
and not removed by it. The check is one batched read for all the values it is given, run in the
caller's guarded session, so an aggregate the caller may not read looks as missing as one that is
not stored or is of another class: the same refusal, the same text, and no way to tell them apart.
A slot whose range is the tenant root takes the tenant's own IRI only, which needs no read.
"""

from collections.abc import Callable, Iterable, Sequence

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.persistence.services.guard_port import CommitCheck, CommitView
from rdf_persistence.persistence.services.transaction import Transaction

_Identity = tuple[str, str, str]


def _identity(reference: Reference) -> _Identity:
    """What makes two references one: a generated model is not hashable, so this is the key to set and dict them by."""
    return reference.key, reference.value, reference.slot.range_name


def refusal(reference: Reference) -> InvalidBody:
    """The refusal of ``reference``, whatever the cause: it names the slot and the value, never why."""
    return InvalidBody(
        f"{reference.key} names {reference.value}, "
        f"which is no {reference.slot.range_name} this tenant holds"
    )


def first_of(unmet: Sequence[Reference]) -> Reference:
    """The reference a refusal names: the first by slot key, then value, whatever the order of the body."""
    return min(unmet, key=lambda r: (r.key, r.value))


def _is_unmet(reference: Reference, tenant: str, left: dict[str, frozenset[str]]) -> bool:
    """True when the value is no tenant root, or no aggregate of an accepted class, the commit leaves."""
    slot = reference.slot
    if slot.tenant_root:
        return reference.value != tenant
    return not set(slot.accepted or ()) & left.get(reference.value, frozenset())


async def unmet_references(
    transaction: Transaction,
    tenant: str,
    references: Iterable[Reference],
    at: Callable[[Reference], None] = lambda reference: None,
) -> list[Reference]:
    """The ``references`` whose value is no aggregate of its slot's class that ``transaction`` leaves.

    ``tenant`` is the tenant's IRI. One read of the store for all the distinct values, none when
    each is the tenant root or is written by ``transaction``. A target accepted from the store is
    also checked at the commit, once the cascade has expanded what it removes: one the cascade
    removes refuses the commit with the same text, after ``at(reference)`` (the reference's write).
    """
    references = list(references)
    to_read = list(dict.fromkeys(r.value for r in references if not r.slot.tenant_root))
    left = await transaction.probe.types_as_left(to_read)
    unmet = [r for r in references if _is_unmet(r, tenant, left)]
    refused = {_identity(r) for r in unmet}
    if kept := [r for r in references if _identity(r) not in refused and not r.slot.tenant_root]:
        transaction.probe.defer(_not_removed(kept, at))
    return unmet


def _not_removed(references: Sequence[Reference], at: Callable[[Reference], None]) -> CommitCheck:
    """The check, run at the commit, that no accepted target is in what the commit removes."""

    async def check(view: CommitView) -> None:
        if gone := [r for r in references if r.value in view.removed]:
            at(first := first_of(gone))
            raise refusal(first)

    return check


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
    named: dict[_Identity, Reference] = {}  # each distinct reference
    index_of: dict[_Identity, int] = {}  # the first write that names it
    for index, references in writes:
        for reference in references:
            named.setdefault(_identity(reference), reference)
            index_of.setdefault(_identity(reference), index)
    unmet = {
        _identity(r)
        for r in await unmet_references(
            transaction, tenant, named.values(), lambda r: at(index_of[_identity(r)])
        )
    }
    for index, references in writes:
        if failing := [r for r in references if _identity(r) in unmet]:
            at(index)
            raise refusal(first_of(failing))
