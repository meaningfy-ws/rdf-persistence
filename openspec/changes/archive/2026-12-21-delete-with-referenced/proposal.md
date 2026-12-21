<!-- Parents: openspec/specs/rp-service-api ("A whole's delete removes its dependent parts"),
     openspec/specs/rp-reverse-references (the referrer guard), openspec/specs/rp-metamodel.
     Seeds: inputs/seed.md and inputs/issues/967.md. -->

# EPIC: A dependent goes with a root it references

> **Status 2026-12-18 (portfolio review):** PLAN gated (9.15, pass), stage 1 not started. Its wait
> is met: #932 is closed. Ready to deliver.

> Shaped 2026-12-08 by the coordinator from #967. Every DEC is the coordinator's choice; the owner
> may overrule any at the PLAN's sign-off. Not planned: the PLAN is derived in its own session.

**Golden-thread parent:** `rp-service-api` (dependent parts deleted with their whole) and
`rp-reverse-references` (the referrer guard, `rp_on_referenced_delete`).

## Appetite

**SMALL** (1 stage). One delete rule extended in the places that already hold it: the metamodel
annotation, the delete's removal set and the referrer guard.

## Why

A dependent aggregate goes with its one whole (`rp_dependent_on`). A record keyed by two roots, A
and B, depends on A but only references B. So deleting B is refused while any record names it, and
nothing lets the delete take the records along (#967). The consumer then has two choices:
- replace the generic delete with its own route, duplicating the guard, the access check and the
  problem answers;
- or ask clients for a two-step delete that is not atomic.

## Solution outline

A reference slot of a dependent class can be marked so that a delete of the referenced root
removes the dependents that name it. The removal happens in the same transaction, under the
caller's access, before the referrer guard judges the root. #967's three acceptance cases are the
scenarios.

## Key decisions

- **DEC-1: a model annotation.** `rp_delete_with_referenced: true` on the dependent's reference
  slot (#967 option A).
  - Reason: delete semantics are already model data (`rp_dependent_on`, `rp_on_referenced_delete`),
    per AGENTS.md Principle 2.
  - Rejected: a delete hook that may add removals (option B). It is code that changes what a guard
    judges, it is invisible in the model, and it is easy to misuse.
- **DEC-2: all or nothing, under the caller's access.**
  - If the caller may not delete one of those dependents, the whole delete is refused.
  - If another referrer that is not marked remains, the delete is refused naming only that
    referrer, and nothing is removed.
- **DEC-3: the generator checks the annotation.** It is allowed only on a single- or multi-valued
  reference slot of a class that has `rp_dependent_on`. Anything else fails generation. The mark
  is read from the class that names `rp_dependent_on`; a subclass that marks differently fails
  generation (the owner, 2026-12-08, Q1).

## Rabbit-holes

- **#932 changes the same reference code** (`_require_own_references`, `whole_ask`). Plan this
  epic after #932's fix merges.
- **The loaded graph of each removed dependent goes too**, as it does in the whole's cascade.
- **Chains** (a dependent's dependents) follow the cascade that exists today. Nothing new.

## No-gos

- No general cascade over plain references of non-dependent classes.
- No delete hooks.
- No change to `rp_on_referenced_delete`.

---

## What Changes

- Metamodel: the `rp_delete_with_referenced` slot annotation and its generator check.
- Delete: the removal set includes the marked dependents, before the referrer guard.
- Docs: `reference/rules-and-checks.adoc` and the delete how-to.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-metamodel`: the annotation.
- `rp-reverse-references`: the guard counts marked dependents as removed.
- `rp-service-api`: the generic delete's cascade.

## Impact

Code: `persistence/services/dependence.py`, the referrer guard, the generator's annotation checks.
Not breaking: no model carries the annotation today.
Position: after the #932 fix session.
