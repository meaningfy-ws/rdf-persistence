<!-- Parents: issue #540, from `generic-write-contract` RISK-5 (its design.md). Requirements:
     `rp-service-api` "One generic router serves every aggregate type" (bodies validated with the
     generated shapes) and, once `generic-write-contract` is archived, "A read body goes back
     unchanged" (a write may name the route's class or a subclass). Builds on:
     `generic-write-contract` stage 2 (write transformers on the generic replace and the batch),
     which must be merged first. Seeds: inputs/seed.md. Answers: inputs/qa.md (Q-1 to Q-4),
     recommended by the planner on 2026-11-30 with the owner away. -->

# EPIC: replace-keeps-its-class

## Appetite

TINY. One concern in one place: the class a generic replace stores. One stage, one PR, built
after `generic-write-contract` stage 2 merges into `develop`. One toy model addition (a subclass
served under its parent's path), so one `make generate`. Golden-thread parents: issue #540 and the
requirements named in the comment above.

## Why

The generic routes serve a class and every class derived from it: a subclass of a root with an
`rp_path` may have none of its own and is then read, replaced and deleted through its parent's
path. A JSON body that names no `type` is read as the route's class, so a replace of a stored
subclass through that path stores the parent class, and every slot only the subclass has is
lost, with a 200. No toy class is served that way, so no test sees it (`inputs/qa.md`, P-1).

## Solution outline

- **A replace takes the class of what it replaces.** Before the body is read, the replace learns
  the stored aggregate's class (the most specific class of the route's family among its stored
  types) and reads the body as that class: a body with no `type` keeps it, a body naming it is
  accepted, a body naming any other class is refused. Only a route whose class has descendants
  pays for the extra read; every other route behaves exactly as today.
- **The same in a batch and for a write transformer.** A batch `PUT` operation and the write
  transformers of `generic-write-contract` stage 2 use the same class.
- **A toy class shows it.** `SpecialIssue`, a kind of `Magazine` with a slot of its own and no
  path of its own. The first task is the test that replaces one through `/magazines/{id}` without
  `type`: red confirms #540; green refutes it, and the change then keeps the test as a guard and
  closes the issue.

The PLAN: [`design.md`](design.md) (DEC-1 to DEC-4 with their options, D-1 to D-5, the error
matrix, the risks) and [`tasks.md`](tasks.md).

## Key decisions

Each was proposed by the planner (owner away), with its context, options and reason in
[`design.md#decisions`](design.md#decisions); **status: proposed — owner to confirm**.

- **DEC-1** Scope: the replace only. A read through the parent's path that answers `{}` for a
  subclass, and a create naming the subclass that is refused, go to a new issue. *Rejected:* the
  whole parent's path (SMALL); refusing subclass writes.
- **DEC-2** A replace whose body names no `type` keeps the stored class. *Rejected:* a 422 naming
  the ambiguity.
- **DEC-3** A replace whose body names a class other than the stored one is 422 `invalid-body`: a
  replace never changes the class. *Rejected:* accepting an explicit class change.
- **DEC-4** The proof is a toy model addition, `SpecialIssue` `is_a: Magazine`. *Rejected:* a
  test-local re-parenting of `Pamphlet`.

## Rabbit-holes

- Do not fix the read of a subclass through its parent's path (the frame answers `{}`) nor the
  create naming a subclass there: both are DEC-1's new issue.
- Do not change `Documents._settled` or `_type_of`: reading the body as the stored class makes them
  give DEC-2 and DEC-3 as they are.
- Do not read the stored aggregate for a route whose class has no descendants: the suite and every
  other route must not see one more store read.
- Do not merge the pre-read into the replace's own session: the version check of `replace_graph`
  already refuses a class changed in between.

## No-gos

- Reading a subclass through its parent's path, single or listed (DEC-1). Trigger: a consumer
  reads one there; the new issue.
- Creating a subclass through its parent's path (DEC-1).
- Changing an aggregate's class by a replace (DEC-3): a delete and a create do it.
- A `type`-less refusal (DEC-2).
- Any change to the IRI policy, the shapes, the generator's checks or `RpModel`.

---

## What Changes

- A generic replace (single route and batch `PUT`) of an aggregate stored as a subclass of the
  route's class keeps that subclass when the body names no `type`, and reads the body's slots as
  the subclass's.
- **BREAKING (narrow)** A replace whose body names a class other than the stored one (an ancestor
  of it included) answers 422 `invalid-body`; it used to store the named class.
- A write transformer on a replace runs for the stored class.
- The toy schema gains `SpecialIssue` (`is_a: Magazine`, slot `theme`, no `rp_path`).
- Docs: `reference/http-api.adoc` *Bodies*; `CHANGELOG.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: one ADDED requirement, "A replace keeps the class of the aggregate it
  replaces".

## Impact

`rdf_persistence/api/services/documents.py` (`stored_class`), `rdf_persistence/api/services/
aggregates.py` (`replace`, `_plan`, a private `_replace_class`); the toy schema
`tests/fixtures/library/books.yaml` and everything `make generate` writes from it (generated
toy artefacts, goldens); tests under `tests/unit/api`; `tests/audit/scenario-map.csv`; docs
`reference/http-api.adoc`; `CHANGELOG.md`. No library model change, no adapter change, no
generator change.
