# family-filters-follow-ups

## Why

`replace-keeps-its-class` (#577, #583, #586) left findings under the floor, filed as #587. The
owner asked to fix them in one follow-up PR rather than a new epic, and decided F-W1: a route
class's own slot stays filterable when a subclass declares it differently (DEC-7 had dropped it,
so adding a subclass could break a filter that worked).

Appetite: SMALL. One PR, one review pass.

## What changes

- **F-W1** (owner, 2026-11-30): a listing takes every listable slot of the route's class, typed by
  that class, unless a concrete class of the family hides it (F-W2 stays closed); a slot only descendants have is kept when every concrete class of the family
  inducing it agrees (DEC-7 unchanged for those).
- **F-S2** the base requirement "Listings are filtered and paged" says the listing's slots, not "the
  type's slots".
- The rest of #587, with no spec change: tests (S2-W2, S2-W3, S2-S1), docs wording (S2-S2,
  F-S24), caching (F-S22, F-S23), one render choice (S1-W6), fewer reads per replace (F-S21), a
  refresh target for the term-models golden (S1-W5), the generator bootstrap (D-27), and one family
  helper (D-15, F-W20, F-W23, F-S1).

## Decisions (owner, 2026-11-30)

- **F-W1**: keep the route class's own slots always (recommended option).
- **Mixin rule** of the family helper: a class that takes a served class as a mixin is in its
  family everywhere, as the server already counts it; the TypeScript `<Class>Family` lists it too.
- **Authority**: the lead commits, pushes and merges this PR on green CI on a branch rebased on
  `develop`, as for `replace-keeps-its-class`.

## No-gos

No change to the listing query's shape, the write rules (DEC-2, DEC-3) or the OpenAPI `anyOf`.
