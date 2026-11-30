<!-- Parents: issue #540, from `generic-write-contract` RISK-5 (its design.md). Requirements:
     `rp-service-api` "One generic router serves every aggregate type" and, once
     `generic-write-contract` is archived, its "A read body goes back unchanged" (a write may name
     the route's class or one of its subclasses). Builds on: `generic-write-contract` stage 2 (write
     transformers on the generic writes and the batch), which must be merged first.
     Seeds: inputs/seed.md. Answers: inputs/qa.md (Q-1 to Q-6); DEC-1 to DEC-4 decided by the owner
     on 2026-11-30 (DEC-1 changed: a re-shape, TINY → SMALL); DEC-5, DEC-6 proposed by the planner. -->

# EPIC: replace-keeps-its-class

## Appetite

SMALL (re-shaped from TINY on 2026-11-30 by the owner's DEC-1). One capability, the generic route
of a class serving its subclasses, touched in a few places: the read, the listing, the members,
the create and the replace. Two stages, one PR each, built after `generic-write-contract` stage 2
merges into `develop`. Two `make generate` runs (the toy class; one listing slot), each the lead's
in its own worktree. Golden-thread parents: issue #540 and the requirements named above.

## Why

The generic route of a class serves that class and its descendants: a subclass of a root with an
`rp_path` may have none of its own and is then reached only through its parent's route. Today that
route fails such an aggregate everywhere but the delete (`inputs/qa.md`, P-1 to P-6): a read
answers `{}`, the listing leaves it out, a collection's members raise, a create naming it is
refused, and a replace with no `type` stores it as the parent, losing its own slots with a 200
(#540). No toy class is served that way, so no test sees any of it.

## Solution outline

- **A route renders an aggregate as the class it is stored as**: the most specific class of the
  route's family among its stored types, for the read, the create's and the replace's answers,
  the listing and the members.
- **A listing of a class lists its descendants' aggregates too**, filtered and sorted by the route
  class's slots.
- **A create may name a subclass of the route's class**; it is minted at the route's IRI.
- **A replace keeps the stored class**: a body with no `type` is read as it, a body naming another
  class is refused. Only a route whose class has descendants reads the store once more.
- **A toy class shows each defect first.** `SpecialIssue`, a kind of `Magazine` with a slot of its
  own and no path of its own. Each stage opens with the tests of its defects, run red.

The PLAN: [`design.md`](design.md) (DEC-1 to DEC-6 with their options, D-1 to D-8, the error
matrix, the risks) and [`tasks.md`](tasks.md).

## Key decisions

Context, options and reasons in [`design.md#decisions`](design.md#decisions).

- **DEC-1** (owner, changed): the parent's route serves a stored subclass fully: read, listing,
  members, create naming it, replace. *Rejected:* the replace only; refusing subclass writes.
- **DEC-2** (owner, as recommended): a replace whose body names no `type` keeps the stored class.
- **DEC-3** (owner, as recommended): a replace whose body names a class other than the stored one
  is 422 `invalid-body`; a class change is a delete then a create.
- **DEC-4** (owner, as recommended): the toy gains `SpecialIssue` `is_a: Magazine`.
- **DEC-5** (proposed): the route's published contract stays its class's: filters, sort, OpenAPI
  and TypeScript name the route class's slots only. *Rejected:* the family's slots.
- **DEC-6** (proposed): a subclass created through its parent's route is minted with the route
  class's IRI `{type}`. *Rejected:* the subclass's own.

## Rabbit-holes

- `served_class` must stay the class a member's *route* is (a served root); the class it renders as
  is `stored_class`. Do not merge the two.
- The listing query must keep one `total` subject (`target`): add the family beside it.
- Do not read the stored aggregate on a replace for a route whose class has no descendants.
- Do not relax `_settled` for the replace: it is read as the stored class, which gives DEC-2 and
  DEC-3 as the code stands.

## No-gos

- Filtering or sorting a parent's listing by a subclass-only slot; a `oneOf` in the OpenAPI or the
  TypeScript (DEC-5). Trigger: a consumer needs to filter on one.
- Changing an aggregate's class by a replace (DEC-3).
- A subclass's own `{type}` in an IRI minted through its parent's route (DEC-6).
- Any change to the IRI policy, the shapes generator, the generator's checks or `RpModel`.

---

## What Changes

- The read, the create's and the replace's answers, the listing and the members render a stored
  subclass of the route's class as that subclass (its `type` and its own slots).
- A listing of a class includes the aggregates of its descendants (`ListPlan` gains the family).
- A create through a class's route may name a descendant in `type` (JSON) or `@type` (JSON-LD),
  single or in a batch.
- A replace keeps the stored class when the body names no `type`; **BREAKING (narrow)** a body
  naming a class other than the stored one (an ancestor included) answers 422 `invalid-body`.
- A write transformer runs for the class the write is of; a JSON-LD body is framed as that class.
- The toy schema gains `SpecialIssue` (`is_a: Magazine`, slot `theme`, no `rp_path`).
- Docs: `reference/http-api.adoc`; `CHANGELOG.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: two ADDED requirements, "A route serves its class's subclasses as
  themselves" and "A replace keeps the class of the aggregate it replaces".

## Impact

`rdf_persistence/api/services/documents.py` (`stored_class`, `served_class`, `_settled`,
`framed_body`), `rdf_persistence/api/services/aggregates.py` (`create`, `replace`, `_plan`),
`rdf_persistence/api/entrypoints/{router,responses}.py`, `rdf_persistence/persistence/services/
listing.py`, the model `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`
(one optional slot of `ListPlan`) and what `make generate` writes from it; the toy schema
`tests/fixtures/library/books.yaml` and its generated artefacts and goldens; tests under
`tests/unit/api`, `tests/unit/persistence`, `tests/integration/api`; `tests/audit/scenario-map.csv`;
docs `reference/http-api.adoc`; `CHANGELOG.md`. No adapter code, no generator change.
