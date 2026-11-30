<!-- PLAN (design half) of replace-keeps-its-class. PLAN = this file + tasks.md.
     Read against develop at 6d5187e5; generic-write-contract stage 2 read at 4f86cd58 (not merged). -->

# Design: replace-keeps-its-class

> Derives from: EPIC `replace-keeps-its-class` (`proposal.md`), issue #540. The open decisions are
> DEC-1 to DEC-4 below (the owner's brief asks for them here, with their options); the EPIC lists
> them by id. Planning decisions are D-1 to D-5. Built after `generic-write-contract` stage 2.

## Context

Code facts (file, symbol, line on `develop` at `6d5187e5`; evidence and probes in `inputs/qa.md`):

- **F-1** `Documents._typed` (`api/services/documents.py` l.290-309) types a JSON body's root as
  the class given (l.297) unless the body names one; `_type_of` (l.311-322) accepts that class or a
  descendant; `_settled` (l.471-472) asks the root to carry that class's own `rdf:type`.
- **F-2** `Aggregates.replace` (`api/services/aggregates.py` l.111-150) parses with the route's
  class (l.140), then in a session `get_graph`, `_require_class` (l.57-64, the family),
  `replace_graph(…, if_version)`. A batch plans with no session (`_plan`, l.231-244), applies in
  one (`_apply`, l.246-268).
- **F-3** `Documents.family(cls)`: the IRIs of `cls` and its descendants; `served_class`
  (l.165-189): the most specific served class, ties by name.
- **F-4** A subclass of a pathed root may have no `rp_path` (`checks/hard.py` `_inherited_path`);
  it is then reached only through its parent's route. The toy has none (`books.yaml`, an `inputs`
  entry of the toy's `rp-manifest.json`).
- **F-5** Stage 2 of `generic-write-contract` (not merged) calls `Aggregates._transformed(tenant,
  principal, cls, iri, data, media_type, *, creating, may_read)` first in `replace` and `_plan`; it
  picks rules by `Documents.body_class(body, cls)`; `_plan` gains `principal`, `may_read`.
- **F-6** The first consumer's web adapters strip `type` before a replace (its F-13).

## Goals / Non-Goals

**Goals**: the ADDED requirement of `specs/rp-service-api/spec.md`; #540 confirmed or refuted by
a test first.

**Non-Goals**: the EPIC's no-gos; P-2 and P-3 (`inputs/qa.md`) beyond what a replace needs.

**How the work succeeds, fails and is checked (R-0003).** Succeeds: every row of T1 and T2 as
stated, every existing test unchanged except the regenerated goldens. Fails: a replace stores a
class other than the stored one; a route whose class has no descendants reads the store once more;
a golden changes beyond the new class and slot. Checked by: the tests below, `make check-all`,
`openspec validate replace-keeps-its-class --strict`.

## Decisions

All four **proposed by the planner, owner to confirm** (tasks.md 0.1); the PLAN follows each
recommendation.

### DEC-1

**Scope.** *Context:* the probes found three defects of a subclass on its parent's route: the
typeless replace re-types it (P-1, the issue), a body naming it is refused (P-2), a read frames it
as `{}` (P-3). *Options:* (a) the replace only; P-2 for creates and P-3 go to a new issue; (b) the
whole route serves the subclass: read, listing, create, replace (SMALL); (c) refuse generic writes
of a stored strict descendant. **Recommended: (a)**: the owner's TINY appetite, and the one
*silent* loss; P-2 and P-3 fail loudly. (c) refuses writes clients send today.

### DEC-2

**A body with no `type`.** *Context:* F-1 types it as the route's class. *Options:* (a) keep the
stored class; (b) 422 `invalid-body` naming the ambiguity when the route's class has descendants.
**Recommended: (a)**: the store holds the class, so nothing is ambiguous, and clients that strip
`type` (F-6) keep working.

### DEC-3

**A body naming another class of the family** (an ancestor, a descendant, a sibling of the stored
class). *Options:* (a) 422 `invalid-body`: a replace never changes the class; (b) accept an
explicit change. **Recommended: (a)**: the class decides the shapes, the IRI's `{type}` under some
policies, the consumer's validators and transformers and the events; a replace would change it
under a version bump and bypass them. A delete and a create change a class.

### DEC-4

**The toy class.** *Options:* (a) `SpecialIssue` `is_a: Magazine` in the toy, slot `theme`, no
`rp_path`, `make generate`; (b) re-parent `Pamphlet` in a test-local view (`nested_documents`
in `tests/unit/api/test_documents.py`): no generate, no route test, and `Pamphlet` keeps its own
path; (c) a test's own schema generated in a temporary folder (`test_replace_internal_values.py`):
no route test. **Recommended: (a)**: the issue's case exactly, tested on the route and the batch,
and reused by DEC-1's new issue; the cost is one `make generate`.

### D-1

**`Documents.stored_class(cls, types) -> ClassDefinition`** (services), beside `served_class`:
of the classes whose IRI is in `family(cls)` and in `types`, the most specific (no other found
one is its descendant); of unrelated ones, the first by name; none → `NotFound(f"no {cls.name}
among {sorted(types)}")`. Docstring: "The class an aggregate read through the route of `cls` is
stored as."

### D-2

**The replace's class** (DEC-2, DEC-3). A private `Aggregates._replace_class(tenant, principal,
cls, iri, may_read) -> ClassDefinition`:

```python
if len(self._documents.family(cls)) == 1:  # no descendant: the stored class is cls
    return cls
async with self._tenancy.tenant_session(tenant, principal, may_read=may_read) as session:
    found = await session.get_graph(iri)
self._require_class(found, iri, cls)
return self._documents.stored_class(cls, (str(t) for t in found[0].objects(URIRef(iri), RDF.type)))
```

`replace` calls it first and passes its answer, `kind`, to `_transformed` and `_triples` in place
of `cls`; its own session keeps `_require_class(found, iri, cls)`. `_plan` does the same for a
`PUT` (not a `POST`, not a `DELETE`); `_Planned` keeps the route's `cls`. Reading the body as
`kind` gives DEC-2 (F-1: the default type is `kind`) and DEC-3 (`_type_of` refuses an ancestor or
sibling, `_settled` a descendant) with no change to `Documents`' parsing. A class changed between
the two sessions changed the version, so `replace_graph` answers `Conflict`.

### D-3

**The toy class** (DEC-4), in `books.yaml` after `Pamphlet`: `SpecialIssue` (title *Special
issue*, `class_uri: lib:SpecialIssue`, `is_a: Magazine`, `slots: [theme]`, annotation `database:
tenant`, no `rp_path`), and the slot `theme` (`slot_uri: lib:theme`, `range: string`, optional).
`make generate`: the toy's generated folders and goldens change by additions for `SpecialIssue` and
`theme` only.

### D-4

**Docs.** `reference/http-api.adoc` `== Bodies`, after *A read goes back as it is*: "A replace
keeps the class the aggregate is stored as: a body without `type` is read as that class, and a
`type` naming any other class answers 422." `CHANGELOG.md` *Unreleased*: *Fixed* (#540) and the
narrow **BREAKING** line of the EPIC. No new page.

### D-5

**No `.feature` file.** TINY, four spec scenarios, each a row of T1 or T2 on the route itself;
`scenario-map.csv` maps them.

## Algorithm / approach

Worked example. `Magazine` (route `magazines`) has the descendant `SpecialIssue`. Tenant T stores
`m1` at `T/magazines/m1` typed `lib:SpecialIssue`, `label` *Winter*, `theme` *snow*, version v1.

- `PUT /libraries/T/magazines/m1`, `If-Match: v1`, `{"id": "…/m1", "label": "Spring"}`.
  `_replace_class`: `family(Magazine)` has two IRIs, so it reads `m1`: types
  `{lib:SpecialIssue}` → `SpecialIssue`. The body is read as `SpecialIssue` (root typed
  `lib:SpecialIssue`), the shapes pass, `replace_graph` at v1 → 200, `m1` still a `SpecialIssue`,
  `label` *Spring*, no `theme` (the body has none: a replace replaces). Today: stored as `Magazine`.
- The same body with `"theme": "rain"` → 200, `theme` *rain*. Today: 422, `theme` is no slot of
  `Magazine`.
- With `"type": "Magazine"` → 422 `invalid-body` "a SpecialIssue cannot be typed 'Magazine'",
  `m1` unchanged. Today: 200, re-typed.
- `PUT /libraries/T/books/b1` (`Book` has no descendant) → no extra read, as today.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Relax `_settled` to accept any descendant | Read the body as the stored class | It would let a replace move the class down (DEC-3) and creates through (DEC-1) |
| Read the stored aggregate for every replace | Only when the route's class has descendants | No other route may pay a store read |
| Pick the transformer by `body_class(body, cls)` with the route's class | Pass the stored class as `cls` | A typeless body would run the parent's rules on a subclass |
| Strip `type` to make a replace pass | Send the read's `type` or none | DEC-3 refuses another class; none keeps the stored one |

## Error matrix

| Failure mode | Detected by | Handling |
|---|---|---|
| No aggregate at the IRI (route with descendants) | `_replace_class`, `_require_class` | `NotFound`, before the body is parsed (a 404 where a bad body used to answer 422 first) |
| Stored aggregate of no class of the family | `_require_class` | `NotFound`, as today |
| Body names no `type` | `_typed` with `kind` | stored as `kind` (DEC-2) |
| Body names `kind` | `_type_of` | accepted |
| Body names an ancestor or sibling of `kind` | `_type_of(value, kind)` | 422 `invalid-body`, nothing written (DEC-3) |
| Body names a descendant of `kind` | `_settled` | 422 `invalid-body` "the body must be a {kind}" (DEC-3) |
| Body names an unrelated class | `_type_of` | 422, as today |
| Body misses a slot `kind` requires | `Documents.validate` (shapes of `kind`) | 422, as today for that class |
| Class changed between the pre-read and the replace | version | `Conflict` from `replace_graph` |
| Stored types hold two unrelated leaves of the family | `stored_class` | the first by name, as `served_class` |
| JSON-LD body without `@type` on a route with descendants | `_settled` with `kind` | 422, as today for any JSON-LD body without its class |
| Batch `PUT` of a subclass without `type` | `_plan` → `_replace_class` | as the single route; a refusal carries the operation's index |
| Route whose class has no descendants | `len(family) == 1` | no extra read; behaviour unchanged |
| A write transformer on the replace of a subclass | `_transformed` with `kind` | the rules of `kind` (its own and its ancestors') run |

## Risks / Trade-offs

All proposed, owner to confirm (R-0002: from this task's own context).

- **RISK-1 Stage 2 merges differently** (outside: the other session's fix pass may rename
  `_transformed` or `_plan`'s parameters; likely, low). Do: task 1.0 re-reads F-2 and F-5 on the
  merged `develop`; D-2 follows the merged names, a delivery decision if anything moves.
- **RISK-2 The toy class ripples** (outside: tests and checks that count or list the toy's classes,
  roots or IRI types, the served TypeScript and OpenAPI goldens; medium, low). Do: task 1.1 runs
  `make generate` in the lead's own worktree and reviews the generated diff (additions for
  `SpecialIssue` and `theme` only); a count that changes is updated in the same commit. If a
  generator check refuses the class, DEC-4 falls back to (c), a delivery decision.
- **RISK-3 One more read per replace** for a route with descendants (who: a consumer with
  subclass families; low, low). Accept: one `get_graph`, and only there.
- **RISK-4 A client re-types on purpose** with an ancestor's `type` (DEC-3; low, low). Do: the
  CHANGELOG's BREAKING line. Accept: it was the issue's silent loss with a different trigger.
- **RISK-5 Other open changes edit `aggregates.py`** (`fine-grained-access`, `second-store`,
  `graphql-read-api`, `ldes-view`; likely, low). Whoever merges second rebases; generated files are
  regenerated, never hand-merged.

## Tests

Tier unit, on the toy service and the fakes. Each written first and run red before the code.
Today's expected result in brackets: a row red today confirms its defect.

| Id | Proves | File |
|---|---|---|
| T1 | Through `/magazines/{id}`, a stored `SpecialIssue`: IRI `kit.iris.mint_aggregate(tenant, "magazine", "magazines")`, triples `kit.documents.expand({"id": iri, "label": "Winter", "theme": "snow"}, SpecialIssue)`, written by `kit.session(tenant, principal).add_graph`; the class read back from `get_graph`: r1 no `type` → 200, still `SpecialIssue` [red: `Magazine`; **the #540 row**]; r2 no `type`, with `theme` → 200, `theme` stored [red: 422]; r3 `type: SpecialIssue` → 200 [red: 422]; r4 `type: Magazine` → 422, unchanged [red: 200]; r5 a stored `Magazine` with `type: SpecialIssue` → 422 [green]; r6 a stored `Magazine` with no `type` → 200, `Magazine` [green] | `tests/unit/api/test_replace_keeps_its_class.py` (new) |
| T2 | The batch: r1 and r4 of T1 as the only `PUT` operation → 200 with the class kept; 422 naming operation 0 | same file |
| T3 | `stored_class`: `[Magazine]`, `[SpecialIssue]`, both, one beside `Book` (ignored), `[Book]` → `NotFound` | `tests/unit/api/test_documents.py` |
| T4 | `_replace_class` opens no session for `Book` (a tenancy double that fails on `tenant_session`) | `tests/unit/api/test_replace_keeps_its_class.py` |
| T5 | A transformer keyed on `Magazine` runs on T1's r1 replace, sees `theme` among its fields, and the class stays `SpecialIssue` | `tests/unit/api/test_write_transformers_route.py` (stage 2's) |

No test is moved or rewritten; the toy's goldens are regenerated (D-3). The spec scenarios are
proven by T1, T2 (D-5); `tests/audit/scenario-map.csv` gets one row per scenario.
