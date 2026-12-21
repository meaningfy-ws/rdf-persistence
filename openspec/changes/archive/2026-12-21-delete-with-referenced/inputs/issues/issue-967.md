# #967 Delete a dependent aggregate with a second whole it only references
## Summary
A dependent aggregate (`rp_dependent_on`) is deleted with its one whole. When it also points at a
second root by a plain reference, deleting that second root is refused while the dependent exists,
and the consumer has no hook to remove the dependents in the same delete.

## Context
- An application keeps a derived cache record per (A, B): a dependent aggregate whose
  `rp_dependent_on` pointer is its A, and which holds a plain single-valued reference to a B. It
  holds a loaded graph. Deleting an A deletes its records (the cascade). Deleting a B should delete
  every record that references it, because a record for a B that no longer exists has no meaning.
- B is deleted through the generic DELETE route. B's class has `rp_on_referenced_delete: refuse`
  (it must keep refusing for its other referrers).
- rdf-persistence release: `v0.39.0`.

## What is missing
1. `rp_dependent_on` names one pointer slot, so a dependent cascades from one whole only.
2. `delete_validators` (`delete_rules`) run on a removal and may only refuse it (`Refused`). They
   cannot add removals to the same transaction.
3. So the generic delete of a B with records answers 409 `refused`, naming the records. The client
   must first delete each record itself (or call a consumer purge route), and then delete B again.
   This takes two requests and is not atomic.

## Expected behaviour / proposed capability
Either of these (the toolkit chooses):
- **A. Cascade over a named reference.** A slot annotation on the dependent's reference slot, for
  example `rp_delete_with_referenced: true`, or a list form of `rp_dependent_on`. A delete of the
  referenced root removes the dependents that reference it in the same transaction, before the
  referrer guard judges the root:
  ```yaml
  CacheRecord:
    annotations:
      rp_dependent_on: of_a
    slot_usage:
      of_b:
        annotations:
          rp_delete_with_referenced: true
  ```
- **B. A delete hook that may add removals.** A consumer rule, registered like `delete_rules`, that
  receives the transaction and may `remove` further roots, under the caller's access:
  ```python
  async def remove_records(old: B, principal, work: RemovalWork) -> None:
      for iri in await work.find(CacheRecord, of_b=old.id):
          work.remove(iri)

  kit = ServiceKit(..., delete_cascades={"B": [remove_records]})
  ```
  Wrong use (a hook that removes the root itself, or a class that is not a root) raises
  `ValueError` at start-up.

## Why it belongs in rdf-persistence
Any model-driven application with a record keyed by two roots meets this. Doing it in the
consumer means one of two things. It can replace the generic delete with its own route, which
duplicates the guard, the access check and the problem answers. Or it can ask clients for a
non-atomic two-step delete. Both bypass the toolkit's delete semantics.

## Acceptance
- Given a dependent record of A that references B, and B with `rp_on_referenced_delete: refuse`,
  when B is deleted through the generic DELETE route, then the record and its loaded graph are
  removed in the same transaction and B is deleted.
- Given B is also referenced by another root that is not marked to go with it, when B is deleted,
  then the delete is refused naming only that root, and no record is removed.
- Given the caller may not delete the record, when B is deleted, then the delete is refused.

## Impact on a consumer
Until this lands, a root that such records reference can be deleted only after a separate purge
of its records, so the consumer's "deleting B deletes its records" requirement cannot be met.


