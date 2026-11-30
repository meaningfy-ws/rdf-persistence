<!-- PLAN (design half) of replace-keeps-its-class. PLAN = this file + tasks.md.
     Read against develop at 6d5187e5; generic-write-contract stage 2 read at 4f86cd58 (not merged).
     Re-shaped 2026-11-30 (DEC-1 changed by the owner: TINY → SMALL). -->

# Design: replace-keeps-its-class

> Derives from: EPIC `replace-keeps-its-class` (`proposal.md`), issue #540. DEC-1 to DEC-6 below
> (the owner's brief asks for them here, with their options); planning decisions D-1 to D-8. Built
> after `generic-write-contract` stage 2. Probes P-1 to P-6: `inputs/qa.md`.

## Context

Code facts (file, symbol, line on `develop` at `6d5187e5`):

- **F-1** `Documents._typed` (`api/services/documents.py` l.290-309) types a JSON body's root as
  the class given (l.297) unless the body names one; `_type_of` (l.311-322) accepts that class or a
  descendant; `_settled` (l.471-472; `_settle` after stage 2) asks the root for that class's own
  `rdf:type`.
- **F-2** `Aggregates.create`/`replace` (`api/services/aggregates.py` l.79-150) parse with the
  route's class; `replace` then `get_graph`, `_require_class` (l.57-64, the family),
  `replace_graph(…, if_version)`. A batch plans with no session (`_plan`, l.231-244).
- **F-3** Every answer of one aggregate goes through `document_response(…, cls, …)`
  (`api/entrypoints/responses.py` l.43-65) with the route's class (`router.py` `_response`,
  l.185-201); a listing item through `_item` (l.315-317), the same. `Documents.frame` with the
  route class's frame answers `{}` for a node typed only as a descendant (P-3).
- **F-4** A listing matches `?root a $target` exactly (`persistence/services/listing.py`
  `_MATCHING`, l.76-80); `ListPlan.target` (slot `plan_class`, `rp_persistence_services.yaml`
  l.273-278) is one IRI and the subject of the total (`total_of`, l.508-513).
- **F-5** `served_class` (`documents.py` l.165-189) knows only classes with an `rp_path`; members
  (`router.py` l.264) and the cascade check (l.424) call it.
- **F-6** A subclass of a pathed root may have no `rp_path` (`checks/hard.py` `_inherited_path`);
  the toy has none. `books.yaml` and `rp_persistence_services.yaml` are `inputs` of
  `rp-manifest.json` files.
- **F-7** Stage 2 calls `Aggregates._transformed(tenant, principal, cls, iri, data, media_type, *,
  creating, may_read)` first in `create`, `replace`, `_plan`; rules by `body_class(body, cls)`; a
  JSON-LD body is framed by `framed_body(data, cls, …)` with `cls`'s frame (P-6).
- **F-8** The first consumer's web adapters strip `type` before a replace (its F-13).

## Goals / Non-Goals

**Goals**: the two ADDED requirements of `specs/rp-service-api/spec.md`, each defect shown by a
red test first. **Non-Goals**: the EPIC's no-gos.

**Succeeds / fails / checked (R-0003).** Succeeds: every row of T1 to T9 as stated, every other
test unchanged but the regenerated goldens. Fails: a stored subclass is rendered, listed or stored
as another class; a route whose class has no descendants reads more or answers differently; a
golden changes beyond `SpecialIssue`, `theme` and the listing slot. Checked by: the tests below,
`make check-all`, `make test-containers` (stage 1, the listing query), `openspec validate
replace-keeps-its-class --strict`.

## Decisions

DEC-1 to DEC-4 **decided by the owner on 2026-11-30**; DEC-5, DEC-6 **proposed, owner to confirm**
(tasks.md 0.1). The PLAN follows each.

### DEC-1

**Scope** (owner, **changed** from the planner's (a)). *Context:* P-1 to P-6, every route of the
parent but the delete fails a stored subclass. *Options:* (a) the replace only; (b) the parent's
route serves the subclass fully; (c) refuse generic writes of a stored strict descendant.
**Decided: (b)**: read, listing, members, create naming the subclass, replace. Appetite SMALL.

### DEC-2

**A replace body with no `type`.** *Options:* (a) keep the stored class; (b) 422 naming the
ambiguity. **Decided: (a)**, as recommended: the store holds the class; clients that strip `type`
(F-8) keep working.

### DEC-3

**A replace body naming another class of the family.** *Options:* (a) 422 `invalid-body`; (b)
accept an explicit change. **Decided: (a)**, as recommended: the class decides the shapes, the
consumer's validators and transformers and the events; a class change is a delete then a create.
CHANGELOG notes the narrow break.

### DEC-4

**The toy class.** *Options:* (a) `SpecialIssue` in the toy, `make generate`; (b) a test-local
re-parenting of `Pamphlet`; (c) a test's own generated schema. **Decided: (a)**, as recommended.

### DEC-5

**The route's published contract for a subclass's own slots** (proposed). *Context:* once listed,
a `SpecialIssue` carries `theme`, which `Magazine` has not. *Options:* (a) the route class's, as
today: a filter or sort on `theme` on `/magazines` is 400 `bad-query`, the OpenAPI and TypeScript
unchanged; reads and writes carry `theme`; (b) the family's: filters and sort take descendant
slots, the OpenAPI bodies a `oneOf` (a generator change). **Recommended: (a)**: (b) is a generator
change and a new contract surface beyond SMALL, and nothing asks for it.

### DEC-6

**The IRI of a subclass created through its parent's route** (proposed). *Options:* (a) minted
with the route class's `{type}` and path, as today; (b) with the subclass's own `{type}`.
**Recommended: (a)**: the route reads `/magazines/{id}` with the route class's `{type}`
(`Aggregates._types`); under a template holding `{type}`, (b) mints an IRI that route cannot read.

### D-1

**`Documents.stored_class(cls, types) -> ClassDefinition`**: of the classes whose IRI is in
`family(cls)` and in `types`, the most specific (no other found one descends from it); unrelated
ones, the first by name; none → `NotFound(f"no {cls.name} among {sorted(types)}")`.
**`served_class(types)`** changes: its candidates are the served classes whose `family` meets
`types` (not only those named), so a member typed only `SpecialIssue` resolves to `Magazine`.

### D-2

**Rendering** (DEC-1 read). `document_response` and `DocumentApi._item` render with
`documents.stored_class(cls, stored.objects(root, RDF.type))`, where `root` is
`root_of_graph(graph_iri)` for `document_response` (`read` is `(stored, graph_iri, version)`) and
the listed `root` for `_item`; members render with
`stored_class(served_class(types), types)`. `Documents.render` itself is unchanged.

### D-3

**Listing** (DEC-1, DEC-5). `rp_persistence_services.yaml`: slot `plan_family` (`alias: targets`,
`range: uri`, multivalued, optional, `slot_uri: rp:planFamily`, description "The IRIs of the
listed class and its descendants; an aggregate of any of them is listed."), added to `ListPlan`;
`make generate`. `Listings.plan` sets `targets` to `family(cls)` sorted; `_MATCHING` becomes
`GRAPH ?graph { ?root a ?type . VALUES ?type { $targets } $patterns }`, `targets` defaulting to
`[target]` when absent; `total_of` keeps `target`. Filters and sort read the route class's slots.

### D-4

**Create** (DEC-1, DEC-6). `_settled` (`_settle`): when `creating`, the root must carry one type of
`family(cls)`; on a replace, `cls`'s own, as today. `create` and `_plan` (`POST`) mint with
`iri_type_of(route class)` as today. Stage 2's `framed_body` frames with `stored_class(cls, <root
types of the parsed graph>)`.

### D-5

**Replace** (DEC-2, DEC-3). `Aggregates._replace_class(tenant, principal, cls, iri, may_read)`:

```python
if len(self._documents.family(cls)) == 1:  # no descendant: the stored class is cls
    return cls
async with self._tenancy.tenant_session(tenant, principal, may_read=may_read) as session:
    found = await session.get_graph(iri)
self._require_class(found, iri, cls)
return self._documents.stored_class(cls, (str(t) for t in found[0].objects(URIRef(iri), RDF.type)))
```

`replace` and `_plan` (`PUT`) call it first and pass its answer, `kind`, to `_transformed` and
`_triples`; `_require_class(found, iri, cls)` and `_Planned.cls` keep the route's class. Read as
`kind`, a body with no `type` is `kind` (F-1), an ancestor or sibling is refused by `_type_of`, a
descendant by `_settled` (not `creating`).

### D-6

**The toy class** (DEC-4), `books.yaml` after `Pamphlet`: `SpecialIssue` (`class_uri:
lib:SpecialIssue`, `is_a: Magazine`, `slots: [theme]`, `database: tenant`, no `rp_path`); slot
`theme` (`slot_uri: lib:theme`, `range: string`, optional). `make generate`.

### D-7

**Docs.** `reference/http-api.adoc` `== Bodies`: a route serves its class's subclasses as
themselves (read, listing, members, create naming one); a replace keeps the stored class, another
`type` is 422; filters and sort take the route class's slots (DEC-5). `CHANGELOG.md`
*Unreleased*: *Fixed* (#540, the read, the listing, the members, the create) and the BREAKING line.

### D-8

**No `.feature` file**: each spec scenario is a row of a route test below, mapped in
`tests/audit/scenario-map.csv`.

## Algorithm / approach

Worked example. Tenant T stores `m1` at `T/magazines/m1`, typed `lib:SpecialIssue`, `label`
*Winter*, `theme` *snow*, version v1; `Magazine`'s family is {Magazine, SpecialIssue}.

- `GET /libraries/T/magazines/m1` → `{"id": "…/m1", "type": "SpecialIssue", "label": "Winter",
  "theme": "snow"}` (`stored_class` → `SpecialIssue`). Today: `{}`.
- `GET /libraries/T/magazines` → `m1` among the items, as above; `?theme=snow` → 400. Today: absent.
- `POST /libraries/T/magazines` `{"type": "SpecialIssue", "label": "Spring", "theme": "rain"}` →
  201, `Location: …/magazines/<id>`, the body as a `SpecialIssue`. Today: 422.
- `PUT …/m1`, `If-Match: v1`, `{"id": "…/m1", "label": "Spring"}` → 200, still a `SpecialIssue`,
  no `theme` (a replace replaces). Today: stored as `Magazine`. With `"type": "Magazine"` → 422,
  unchanged. Today: 200, re-typed.
- `PUT /libraries/T/books/b1` (no descendant) → no extra read, as today.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Render or frame with the route's class | `stored_class(cls, types)` | The route class's frame answers `{}` for a subclass (P-3) |
| Make `served_class` answer the subclass | `served_class` = the route; `stored_class` = the rendering | The cascade check and the route need the served root |
| Relax `_settled` for the replace | Read the replace body as the stored class | It would let a replace move the class down (DEC-3) |
| Read the stored aggregate on every replace | Only when the route's class has descendants | No other route may pay a store read |
| Mint a created subclass with its own `{type}` | The route class's (DEC-6) | The creating route must read it back |

## Error matrix

| Failure mode | Detected by | Handling |
|---|---|---|
| Stored subclass read, listed, a member | `stored_class` | rendered as the subclass |
| Stored types hold two unrelated leaves of the family | `stored_class` | the first by name, as `served_class` |
| A member of no served class's family | `served_class` | `StoredDataInvalid`, as today |
| Filter or sort on a subclass-only slot | `Listings.plan` | 400 `bad-query` (DEC-5) |
| Create naming a descendant (JSON `type`, JSON-LD `@type`) | `_type_of`, `_settled` (`creating`) | 201, minted at the route's IRI (DEC-6) |
| Create naming an unrelated class | `_type_of` | 422, as today |
| Replace body with no `type` | `_typed` with `kind` | stored as `kind` (DEC-2) |
| Replace body naming an ancestor or sibling of `kind` | `_type_of(value, kind)` | 422 `invalid-body`, unchanged (DEC-3) |
| Replace body naming a descendant of `kind` | `_settled` (not `creating`) | 422 "the body must be a {kind}" (DEC-3) |
| No aggregate at the IRI (route with descendants) | `_replace_class` | 404 before the body is parsed (a bad body used to answer 422 first) |
| Class changed between the pre-read and the replace | version | `Conflict` from `replace_graph` |
| Body misses a slot the subclass requires | shapes of the subclass | 422 |
| Batch `POST` or `PUT` of a subclass | `_plan` | as the single route; a refusal carries the operation's index |
| JSON-LD write of a subclass with a transformer | `framed_body` with `stored_class` | framed as the subclass (P-6) |
| Route whose class has no descendants | `len(family) == 1`; one-IRI `VALUES` | no extra read; same query result |

## Risks / Trade-offs

All proposed, owner to confirm (R-0002: from this task's context).

- **RISK-1 Stage 2 merges differently** (the other session's fix pass may rename `_transformed`,
  `_settle`, `framed_body` or `_plan`'s parameters; likely, low). Do: task 1.0 re-reads F-2, F-7 on
  the merged `develop`; the merged names win, a delivery decision.
- **RISK-2 The toy class ripples** (tests and checks that count the toy's classes, roots or IRI
  types; the OpenAPI and TypeScript goldens; medium, low). Do: task 1.1 reviews the generated diff
  (additions only); a changed count is updated in that commit. A generator check refusing the
  class: DEC-4 falls back to (c), a delivery decision.
- **RISK-3 The listing query changes on every store** (Fuseki, Oxigraph, the fake; a `VALUES` per
  listing; low, medium). Do: T5 on Fuseki; `make test-containers` in stage 1.
- **RISK-4 `served_class` widens** (a member of a non-served subclass now resolves; a consumer
  relying on `StoredDataInvalid` there; low, low). Accept.
- **RISK-5 One more read per replace** on a route with descendants (low, low). Accept.
- **RISK-6 A client re-types on purpose** with an ancestor's `type` (DEC-3; low, low). Do: the
  CHANGELOG's BREAKING line.
- **RISK-7 Other open changes edit `aggregates.py`, `router.py`, `listing.py`**
  (`fine-grained-access`, `second-store`, `graphql-read-api`, `ldes-view`; likely, low). Whoever
  merges second rebases; generated files are regenerated, never hand-merged.

## Tests

Unit tier on the toy service and the fakes unless named; each written first and run red. Fixture:
a `SpecialIssue` stored at `kit.iris.mint_aggregate(tenant, "magazine", "magazines")`, triples
`kit.documents.expand({"id": iri, "label": "Winter", "theme": "snow"}, SpecialIssue)`, written by
`kit.session(tenant, principal)` `add_graph`. Today's result in brackets.

| Id | Proves | File |
|---|---|---|
| T1 | Read: `GET /magazines/{id}` → `type` `SpecialIssue`, `theme` [red: `{}`]; JSON-LD and Turtle the same triples | `tests/unit/api/test_subclass_under_parent_path.py` (new) |
| T2 | Listing: `GET /magazines` lists it as a `SpecialIssue`, `total` counts it [red: absent]; `?label=Winter` finds it; `?theme=snow` and `?sort=theme` → 400 [green]; `GET /books` unchanged [green] | same file |
| T3 | Members: a `Shelf` naming it (its `member_class` admits a magazine) lists it as a `SpecialIssue` [red: `StoredDataInvalid`] | same file |
| T4 | `stored_class`: `[Magazine]`, `[SpecialIssue]`, both, beside `Book`, `[Book]` → `NotFound`; `served_class([SpecialIssue])` → `Magazine` | `tests/unit/api/test_documents.py` |
| T5 | The `magazines` listing holds a `SpecialIssue` on Fuseki (integration) | `tests/integration/api/test_listing.py` |
| T6 | Create: `type: SpecialIssue` (JSON) and `@type` (JSON-LD) → 201, rendered as it, readable at its `Location` [red: 422]; no `type` → `Magazine` [green]; `type: Book` → 422 [green]; a batch `POST` naming it → 200 [red] | `tests/unit/api/test_subclass_under_parent_path.py` |
| T7 | Replace: r1 no `type` → 200, still `SpecialIssue` [red: `Magazine`; **the #540 row**]; r2 no `type` with `theme` → 200 [red: 422]; r3 `type: SpecialIssue` → 200 [red: 422]; r4 `type: Magazine` → 422, unchanged [red: 200]; r5 a stored `Magazine` with `type: SpecialIssue` → 422 [green]; r6 a stored `Magazine`, no `type` → `Magazine` [green]; r1 and r4 as a batch `PUT` → 200 / 422 naming operation 0 | same file |
| T8 | `_replace_class` opens no session for `Book` (a tenancy double failing on `tenant_session`) | same file |
| T9 | A transformer keyed on `Magazine` runs on T6's create and T7's r1, sees `theme` among its fields; a JSON-LD create of a `SpecialIssue` is framed as one [red: `{}`] | `tests/unit/api/test_write_transformers_route.py` (stage 2's) |

No test is moved. Rewritten: any assertion of `tests/unit/persistence/test_listing_query.py` on the
query text, for `VALUES` (task 1.4); it stays in the unit lane and still proves the query's shape.
