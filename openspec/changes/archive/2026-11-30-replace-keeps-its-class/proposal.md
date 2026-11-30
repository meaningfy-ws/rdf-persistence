<!-- Parents: issue #540, from `generic-write-contract` RISK-5 (its design.md). Requirements:
     `rp-service-api` "One generic router serves every aggregate type" and, once
     `generic-write-contract` is archived, its "A read body goes back unchanged" (a write may name
     the route's class or one of its subclasses); `rp-generation` (the served TypeScript). Builds
     on: `generic-write-contract` stage 2, which must be merged first.
     Seeds: inputs/seed.md. Answers: inputs/qa.md (Q-1 to Q-10). Decided by the owner on
     2026-11-30: DEC-1 (changed: TINY → SMALL), DEC-2 to DEC-4, DEC-5 (changed: SMALL → MEDIUM),
     DEC-6; DEC-7 to DEC-10 accepted as recommended. -->

# EPIC: replace-keeps-its-class

## Appetite

MEDIUM (re-shaped twice on 2026-11-30 by the owner: TINY → SMALL by DEC-1, SMALL → MEDIUM by
DEC-5). One capability, a class's generic route serving its subclasses, with its published contract
(listing parameters, OpenAPI, TypeScript), tests and docs. Three stages, one PR each, built after
`generic-write-contract` stage 2 merges. Three `make generate` runs (the toy class; a listing slot;
the TypeScript generator), each in the lead's or builder's own worktree. Golden-thread parents:
issue #540 and the requirements named above.

## Why

The generic route of a class serves that class and its descendants: a subclass of a root with an
`rp_path` may have none of its own and is then reached only through its parent's route. Today that
route fails such an aggregate everywhere but the delete (`inputs/qa.md`, P-1 to P-6): a read
answers `{}`, the listing leaves it out, a collection's members raise, a create naming it is
refused, and a replace with no `type` stores it as the parent, losing its own slots with a 200
(#540). And the route's contract does not know the subclass: no filter or sort on its slots, no
body in the OpenAPI or the TypeScript (P-7, P-8).

## Solution outline

- **Stage 1, reads.** A route renders an aggregate as the class it is stored as (the most specific
  class of the route's family among its stored types): the read, the answers of the writes, the
  listing, the members. A listing of a class lists its descendants' aggregates.
- **Stage 2, writes.** A create may name a subclass and is minted at the route's IRI. A replace
  keeps the stored class: a body with no `type` is read as it, a body naming another is refused.
- **Stage 3, the family's contract.** The listing filters and sorts by any slot of the family; the
  OpenAPI gives each body and item of the route as any of the family's classes; the generated
  TypeScript names each family as a union type.
- **A toy class shows each defect first**: `SpecialIssue`, a kind of `Magazine` with a slot of its
  own and no path of its own. Each stage opens with its tests, run red.

The PLAN: [`design.md`](design.md) (DEC-1 to DEC-10 with their options, D-1 to D-11, the error
matrix, the risks) and [`tasks.md`](tasks.md).

## Key decisions

Context, options and reasons in [`design.md#decisions`](design.md#decisions).

- **DEC-1** (owner, changed): the parent's route serves a stored subclass fully.
- **DEC-2** (owner): a replace whose body names no `type` keeps the stored class.
- **DEC-3** (owner): a replace naming another class is 422; a class change is a delete then a create.
- **DEC-4** (owner): the toy gains `SpecialIssue` `is_a: Magazine`.
- **DEC-5** (owner, changed): the route's contract is the family's: filters, sort, OpenAPI bodies,
  TypeScript.
- **DEC-6** (owner): a subclass created through its parent's route gets the route class's IRI `{type}`.
- **DEC-7** (owner, as recommended; refined in delivery): a slot only descendants have, which the
  family's concrete classes induce differently or not as listable, is not filterable (D-31); the
  route class's own slots stay filterable whatever a descendant declares (owner, F-W1, delivered
  in `family-filters-follow-ups`); family slots apply to a path filter's first hop only (D-31).
- **DEC-8** (owner, as recommended): the OpenAPI lists the alternatives as `anyOf`, no discriminator.
- **DEC-9** (owner, as recommended): the TypeScript gains `<Class>Family` union types.
- **DEC-10** (owner, as recommended): `absent=<slot>` means no value, whatever the class.

## Rabbit-holes

- `served_class` stays the class of a member's route; `stored_class` is the class it renders as.
- The listing query keeps one `total` subject (`target`); the family sits beside it.
- The OpenAPI's component schemas stay as generated: the alternatives are composed at run time.
- The TypeScript keeps flat interfaces and no `type` field (`generic-write-contract` DEC-10): only
  a union alias is added.
- Do not read the stored aggregate on a replace for a route whose class has no descendants.

## No-gos

- Changing an aggregate's class by a replace (DEC-3).
- A subclass's own `{type}` in an IRI minted through its parent's route (DEC-6).
- A discriminator, a required `type`, or a `type` field in the TypeScript (DEC-8, DEC-9).
- Filtering on a descendant-only slot the family's classes disagree on (DEC-7).
- Any change to the IRI policy, the shapes generator, the component schemas or `RpModel`.

---

## What Changes

- The read, the answers of the writes, the listing and the members render a stored subclass of the
  route's class as that subclass; a listing includes the descendants' aggregates.
- A create may name a descendant in `type` or `@type`, single or in a batch.
- A replace keeps the stored class with no `type`; **BREAKING (narrow)** a body naming another
  class answers 422.
- A listing filters and sorts by any slot of the family (DEC-7, DEC-10).
- The OpenAPI of a route whose class has descendants gives its bodies and items as `anyOf` the
  family's concrete classes, and its parameters include the family's slots; the descendants are
  published as components (D-28). **BREAKING** for a client generated from the document, for such
  routes only.
- The generated TypeScript adds `<Class>Family` for each served class with concrete descendants;
  **BREAKING (narrow)** a declared class or enum of that name is refused at generate time.
- The toy gains `SpecialIssue`; docs `reference/http-api.adoc`, `user-manual` TypeScript page;
  `CHANGELOG.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: two ADDED requirements, "A route serves its class's subclasses as themselves"
  and "A replace keeps the class of the aggregate it replaces".
- `rp-service-api`: one MODIFIED requirement, "A read body goes back unchanged": a create may name a
  subclass, a replace only the stored class (D-33; `generic-write-contract` was archived first).
- `rp-generation`: one ADDED requirement, "The TypeScript names the family of a served class".

## Impact

Library: `api/services/{documents,aggregates}.py`, `api/entrypoints/{router,responses,openapi}.py`,
`persistence/services/listing.py` (the listing query gains `VALUES` and, on the IRI page,
`DISTINCT`: D-19), the model `rp_persistence_services.yaml` (one optional `ListPlan` slot).
Generator: `rdf_persistence_generation/extensions/typescript.py`,
`templates/typescript/module.ts.jinja`, the model `rp_generation.yaml` (`TsUnion`,
`TsModule.unions`: D-27). Toy: `books.yaml`; generated artefacts and goldens
(`golden/openapi/openapi.json`, `golden/served_typescript/`). Tests under `tests/unit/{api,
persistence}`, `tests/generator/unit`, `tests/integration/api`; `tests/audit/scenario-map.csv`; docs;
`CHANGELOG.md`. No adapter code.

## Delivered (reconciled 2026-11-30)

Stage 1 #577, stage 2 #583 (closed #540), stage 3 #586, archive #588; the owner skipped the demo
(`evidence/acceptance.md`). Delivery decisions D-12 to D-33 in `design.md`; the findings left
under the floor went to #587 and are delivered by `family-filters-follow-ups`, with F-W1 decided by
the owner and the family helper's mixin rule (a class that takes a served class as a mixin is in
its family everywhere).
