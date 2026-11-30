<!-- PLAN (design half) of replace-keeps-its-class. PLAN = this file + tasks.md.
     Read against develop at 6d5187e5; generic-write-contract stage 2 read at 4f86cd58 (not merged).
     Re-shaped twice on 2026-11-30 by the owner (DEC-1: TINY → SMALL; DEC-5: SMALL → MEDIUM). -->

# Design: replace-keeps-its-class

> Derives from: EPIC `replace-keeps-its-class` (`proposal.md`), issue #540. DEC-1 to DEC-10 below
> (the owner's brief asks for them here, with their options); planning decisions D-1 to D-11.
> Built after `generic-write-contract` stage 2. Probes P-1 to P-9: `inputs/qa.md`.

## Context

Code facts (file, symbol, line on `develop` at `6d5187e5`):

- **F-1** `Documents._typed` (`api/services/documents.py` l.290-309) types a JSON body's root as
  the class given (l.297) unless the body names one; `_type_of` (l.311-322) accepts that class or a
  descendant; `_settled` (l.471-472; `_settle` after stage 2) asks the root for that class's own type.
- **F-2** `Aggregates.create`/`replace` (`api/services/aggregates.py` l.79-150) parse with the
  route's class; `replace` then `get_graph`, `_require_class` (l.57-64, the family),
  `replace_graph(…, if_version)`. A batch plans with no session (`_plan`, l.231-244).
- **F-3** Every answer of one aggregate goes through `document_response(…, cls, …)`
  (`api/entrypoints/responses.py` l.43-65) with the route's class; a listing item through
  `DocumentApi._item` (`router.py` l.315-317). The route class's frame answers `{}` for a node typed
  only as a descendant (P-3).
- **F-4** A listing matches `?root a $target` (`persistence/services/listing.py` `_MATCHING`,
  l.76-80); `ListPlan.target` (slot `plan_class`, `rp_persistence_services.yaml` l.273-278) is one
  IRI, the total's subject. Filters and sort resolve slots on the route class only
  (`Listings._slot`, l.338-342; `listable_slots`, `sort_keys`, l.168-194).
- **F-5** `served_class` (`documents.py` l.165-189) knows only classes with an `rp_path`; members
  (`router.py` l.264) and the cascade check (l.424) call it.
- **F-6** `AggregateOpenApi` (`api/entrypoints/openapi.py` l.535-638) points bodies and items at
  `_ref(cls.name)` and filters at `_ref(cls.name, "/properties/<slot>")`; the component schemas are
  generated per class (`rdf_persistence_generation/components.py`), `additionalProperties: false`.
- **F-7** The served TypeScript is one flat interface per class (`extensions/typescript.py`
  `ToolkitTypescriptGenerator`, `templates/typescript/module.ts.jinja`, `import type`), no `type`
  field; `_clashes` (l.210-224) refuses names the served types reserve.
- **F-8** A subclass of a pathed root may have no `rp_path` (`checks/hard.py` `_inherited_path`);
  the toy has none. `books.yaml`, `rp_persistence_services.yaml` and every file of
  `rdf_persistence_generation/` are `inputs` of `rp-manifest.json` files.
- **F-9** Stage 2 calls `Aggregates._transformed(…, cls, …)` first in `create`, `replace`, `_plan`;
  a JSON-LD body is framed by `framed_body(data, cls, …)` with `cls`'s frame (P-6).
- **F-10** The first consumer's web adapters strip `type` before a replace (its F-13).

## Goals / Non-Goals

**Goals**: the ADDED requirements of `specs/rp-service-api/spec.md` and
`specs/rp-generation/spec.md`, each defect shown by a red test first. **Non-Goals**: the No-gos.

**Succeeds / fails / checked (R-0003).** Succeeds: every row of T1 to T12 as stated; every other
test unchanged but the regenerated goldens and the deliberate OpenAPI golden. Fails: a stored
subclass rendered, listed or stored as another class; a route or a module without descendants
changes in any answer, document or generated file. Checked by: the tests below, `make check-all`
per stage, `make test-containers` (stage 1), `openspec validate replace-keeps-its-class --strict`.

## Decisions

Owner, 2026-11-30: DEC-1 to DEC-6 as below; DEC-7 to DEC-10 accepted as recommended (tasks.md 0.1c).

| Id | Context | Options | Decided / recommended, and why |
|---|---|---|---|
| DEC-1 | P-1 to P-6: every route of the parent but the delete fails a stored subclass | (a) the replace only; (b) the route serves it fully; (c) refuse subclass writes | **Owner: (b)**, changed from (a) |
| DEC-2 | F-1: a body with no `type` is the route's class | (a) keep the stored class; (b) 422 | **Owner: (a)**: the store holds the class; F-10's clients keep working |
| DEC-3 | A replace body naming another class of the family | (a) 422; (b) accept the change | **Owner: (a)**: the class decides shapes, rules, events; delete then create changes it |
| DEC-4 | No toy class fits (F-8) | (a) `SpecialIssue` in the toy; (b) a test-local view; (c) a test's own schema | **Owner: (a)** |
| DEC-5 | The route's contract knows only its class (F-4, F-6, F-7) | (a) the route class's; (b) the family's | **Owner: (b)**, changed from (a): filters, sort, OpenAPI, TypeScript |
| DEC-6 | A subclass created through its parent's route | (a) the route class's IRI `{type}`; (b) its own | **Owner: (a)**: the route reads with its class's `{type}` |
| DEC-7 | A slot name the family's classes induce with another `slot_uri`, `range` or `multivalued` | (a) not filterable: 400, not in the OpenAPI; (b) a generator hard check refuses the schema; (c) typed by the first class by name | **Recommended: (a)**: no schema refused for a listing detail; the parameters published are those that work; (c) shifts as classes are added |
| DEC-8 | How the OpenAPI lists the alternatives | (a) `anyOf` of the concrete classes, no discriminator; (b) `oneOf` + `discriminator` on `type` | **Recommended: (a)**: `type` is optional (DEC-2) and a `Magazine` body is valid as a `SpecialIssue` (P-9), so (b) refuses valid bodies |
| DEC-9 | The TypeScript has no family (F-7) | (a) `export type <Class>Family = <Class> \| …` per served class with concrete descendants; (b) no change | **Recommended: (a)**: DEC-5's contract, typed for clients |
| DEC-10 | `absent=<slot>` on a slot only some classes have | (a) no value, whatever the class; (b) only classes that have the slot | **Recommended: (a)**: one rule for every slot, the same query |

### D-1

**`Documents.stored_class(cls, types)`**: of the classes whose IRI is in `family(cls)` and in
`types`, the most specific; unrelated ones, the first by name; none → `NotFound`.
**`served_class(types)`**: its candidates become the served classes whose `family` meets `types`.

### D-2

**Rendering.** `document_response` and `DocumentApi._item` render with `stored_class(cls,
stored.objects(root, RDF.type))` (`root` = `root_of_graph(graph_iri)`, or the listed root); members
with `stored_class(served_class(types), types)`. `Documents.render` unchanged.

### D-3

**Listing membership.** `rp_persistence_services.yaml`: `ListPlan` slot `plan_family` (`alias:
targets`, `range: uri`, multivalued, optional, `slot_uri: rp:planFamily`); `make generate`.
`Listings.plan` sets `targets` = `family(cls)`, sorted; `_MATCHING` becomes `GRAPH ?graph { ?root a
?type . VALUES ?type { $targets } $patterns }`, `[target]` when absent; `total_of` keeps `target`.

### D-4

**Create** (DEC-6). `_settled`: when `creating`, the root carries one type of `family(cls)`; on a
replace, `cls`'s own, as today. Minting unchanged (`iri_type_of(route class)`). `framed_body` frames
with `stored_class(cls, <root types of the parsed graph>)`.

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

`replace` and `_plan` (`PUT`) pass its answer, `kind`, to `_transformed` and `_triples`;
`_require_class` and `_Planned.cls` keep the route's class.

### D-6

**Toy** (DEC-4): `books.yaml`, `SpecialIssue` (`class_uri: lib:SpecialIssue`, `is_a: Magazine`,
`slots: [theme]`, `database: tenant`, no `rp_path`); slot `theme` (`lib:theme`, string, optional).

### D-7

**Family slots** (DEC-5, DEC-7, DEC-10), `persistence/services/listing.py`:
`family_listable_slots(view, cls) -> dict[str, SlotDefinition]`: `listable_slots(view, cls)`, plus
each name listable on another class of `family(cls)`, kept when every class of the family that
induces it agrees on `slot_uri`, `range` and `multivalued` (the induced slot of the first such
class by name), else left out. `Listings._listable`, `sort_keys` and the OpenAPI use it; a path
filter's first hop may be a family slot. Equality and contains on a slot an aggregate's class lacks
never match it; `absent` matches it; a sort puts it first ascending (no value), as today.

### D-8

**OpenAPI** (DEC-5, DEC-8), `api/entrypoints/openapi.py`, at run time: `AggregateOpenApi` computes
`kinds` = the concrete, non-mixin classes of `family(cls)`, `cls` first, then by name;
`self._schema` = `_ref(cls.name)` for one kind, else `Schema(anyOf=[_ref(k.name) for k in kinds])`
(create and replace request bodies; read, create, replace answers; listing items). Filters come from
`family_listable_slots`, each `_ref` pointing at the first kind that has the slot. A route whose
class has no descendant: the document byte-identical. The toy's golden is rewritten by
`make refresh-served-golden` (lead), reviewed: only `magazines` changes.

### D-9

**TypeScript** (DEC-9), the generator: `extensions/typescript.py` gains `TsUnion(name, members)`
and `TsModule.unions`; for each class the module declares that is a served root (`served_roots`)
with concrete descendants, `<Class>Family` = the class then its concrete descendants by name;
descendants of other modules join the module's `import type`. `module.ts.jinja` writes `export type
{{ name }} = {{ members | join(" | ") }};` after the interfaces. A class or enum declared as
`<Class>Family` beside such a class → `SchemaGenerationError` naming both. Every file is an
`rp-manifest` input: the builder works in its own worktree and runs `make generate` there.

### D-10

**Docs.** `reference/http-api.adoc` `== Bodies` and the listing section: a route serves its class's
subclasses as themselves; a replace keeps the stored class; filters and sort take the family's slots
(DEC-7, DEC-10); the OpenAPI's `anyOf`. `user-manual/generate.adoc`: `<Class>Family`.
`CHANGELOG.md` *Unreleased*: *Fixed* (#540 and the reads, the create), *Added* (family filters,
`anyOf`, `<Class>Family`), the BREAKING line.

### D-11

**No `.feature` file**: each spec scenario is a row of a route or generator test, mapped in
`tests/audit/scenario-map.csv`.

## Delivery decisions

Taken by the lead during delivery (R-0007), shown to the owner at the end.

- **D-12** (task 1.0, RISK-1) `generic-write-contract` merged and archived; re-read on `develop` at
  `401c4964c`: `Aggregates.replace`, `_plan`, `_transformed`, `_triples`, `Documents.framed_body`,
  `served_class`, `family`, `serves`, `_typed`, `_type_of` hold as cited. `_settled` is now
  `Documents._settle` (l.548); D-4 reads it so. No brief changes otherwise.
- **D-13** Serena is rooted at the main checkout and is not switched in this session: builders read
  and edit with absolute worktree paths only (`develop/agents.adoc#serena-worktree`).
- **D-14** (task 1.1, RISK-2) Regenerating the toy with `SpecialIssue` makes `Magazine.frame.jsonld`
  match `["Magazine", "SpecialIssue"]` (the frame generator already lists descendants) and relabels
  the blank nodes of `shapes.ttl`; every other generated change is an addition. Accepted: no
  generator change; P-3's `{}` read is re-checked by T1 on this frame.
- **D-15** (task 1.4) `Listings` sits in the persistence layer and cannot call `Documents.family`
  (api). It derives the family from its `SchemaView` in one line,
  `sorted(view.get_uri(c, expand=True) for c in view.class_descendants(cls.name))`, as
  `reference_collections.py` already does. A shared schema-layer helper would edit
  `schema_structure.py`, an `rp-manifest` input, mid-stage: left as a follow-up.
- **D-16** (tasks 1.1, 1.3) T1 and T3 were green before D-2: the regenerated `Magazine` frame
  (D-14) already frames a `SpecialIssue` root with its own `type` and slots, and the widened
  `served_class` (D-1) finds the member's root. D-2 is kept as planned (the subclass's own frame
  carries directives its parent's lacks, and stage 2's create and replace answers go through it),
  with no red row of its own. D-2's root is the route's IRI, passed to `document_response`, not
  `root_of_graph(graph_iri)`: a tenant's root is stored in the meta graph.
- **D-17** (review set, P-0005, `develop/agents.adoc#challenge`) Each stage gets one review pass of
  lenses L2 and L3 together, in place of MEDIUM's two grouped runs; the full review (L1, L2, L3 as
  separate passes, L4 with L5) runs once, after stage 3.
- **D-18** (stage 1 impact, AGENTS.md: HIGH or CRITICAL goes to the developer) GitNexus rates
  `document_response` CRITICAL upstream: one direct caller (`DocumentApi._response`), but every
  read, create and replace route of every class and the tenant root reach it. It is D-2's planned
  change; the full unit lane (10264 passed) and the container lane (398 passed) cover those routes.
  Proceeding under the owner's merge grant; reported to the owner in the stage note and the final
  report.
- **D-19** (stage 1 review, finding S1-W3, re-labelled Critical: this stage introduced it and it
  drops aggregates from a page silently) `?root a ?type . VALUES ?type { … }` yields one row per
  matching type, and the IRI-ordered page selects `?root ?graph` without `DISTINCT`: a root typed
  as two classes of the family fills two rows of `LIMIT`, so a page is short and an aggregate falls
  between pages while `total` counts it. Fix: `SELECT DISTINCT` in that page query, and a
  `test_listing_query` row for a root with two family types.
- **D-20** (stage 2 impact) GitNexus rates `Aggregates.replace` HIGH upstream: every replace route
  reaches it. It is D-5's planned change; the unit lane covers those routes. Proceeding under the
  owner's merge grant; reported in the final report.
- **D-21** (task 2.1) D-4 alone left a JSON create naming `SpecialIssue` refused: a JSON body's
  root keys were resolved on the route's class (`Documents._plain_document`). The root now takes
  the slots of the class its `type` names (`_named_class`), which `_type_of` still holds to the
  route's family; a replace naming a class other than the stored one is refused by `_settle` or
  `_type_of`, as DEC-3 says.
- **D-22** (owner, stage 2) Test runs kept to what can tell something new: builders run only the
  test files they edit, then `make lint check-quality`; no `make test-changed`, no `make test-seed`.
  The lead's `make check-all` per stage stays; a fix pass re-runs only the tests it touches.
- **D-23** (stage 2 review, S2-C1, Critical) A JSON-LD replace whose root carries both the stored
  class and a descendant (`@type: [Magazine, SpecialIssue]` on a stored `Magazine`) passed
  `_settle` and `_reached` and re-typed the aggregate, against DEC-3. Fix: the replace branch of
  `_settle` also refuses a root carrying any other type of `family(kind)` (422), with its T7 row.
  This touches the replace branch D-5 meant to leave alone; the check only narrows it.
- **D-24** (stage 2 review, S2-W1) The BREAKING line sat under *Added*; moved under *⚠ BREAKING*
  (`lead-fixed: S2-W1`), since D-10 asks for it there.
- **D-25** (stage 2 gates, S2-S3 re-labelled Critical) `make check-all` failed
  `tests/unit/tooling/test_no_cross_test_imports.py`: a test module imported `store` from another.
  `Issue` and `store` moved to the helper `tests/unit/api/subclass_issue.py` (`lead-fixed: S2-S3`,
  a move, no logic change).
- **D-26** (stage 3, D-22) Task 3.1 is folded into 3.2/3.3 and 3.4: each builder writes its own
  confirming tests (T10, T11, T12) and runs them red first; one builder does 3.2 then 3.3, each
  writes its part of 3.5. Fewer dispatches, the same tests.
- **D-27** (task 3.4) `TsUnion` and `TsModule.unions` are modelled in `rp_generation.yaml` and
  generated, as every `Ts*` structure is (models, not dicts). Generating a model the generator
  imports needs a bootstrap step the builder did by hand (a temporary fallback import, removed):
  a follow-up.
- **D-28** (task 3.3) `component_roots` lists the concrete classes of each served family:
  `SpecialIssue` has no `rp_path`, so without it the `anyOf` refs point at nothing. The golden adds
  the `SpecialIssue` component; every other golden change is on the `magazines` routes.
- **D-29** (stage 3 impact) GitNexus rates `listable_slots` HIGH (every listing); D-7 leaves it
  unchanged and adds `family_listable_slots` beside it.
- **D-30** (review, replaces D-17's final review) The final review is MEDIUM's two grouped runs
  (L1+L2, L3+L4+L5) over the whole change (#577, #583, stage 3), not four single passes: the same
  lenses, fewer runs (D-22).
- **D-31** (final review, F-W2 and F-W3 re-labelled Critical: both new in stage 3, one leaks
  hidden values, one stops the service starting) `family_listable_slots` walked every descendant
  and checked agreement only where the slot was listable: a slot internal on one class and plain on
  another became a filter over hidden values (F-W2); a slot only an abstract descendant induces
  became a filter whose `$ref` points at no property, a `KeyError` in `install_openapi` (F-W3).
  Fix: family slots are computed over the class and its concrete, non-mixin descendants, and a
  name is dropped when any of them induces it as not listable.
  F-W4 joins it, re-labelled Critical by the gate: path filters took family slots on every hop, so
  `lends.label` through the abstract `LendingItem` was accepted, against the existing requirement
  "A listing filters through references" and its test; family slots apply to the first hop only,
  as D-7 planned.
- **D-32** (final review, F-W21) The OpenAPI `anyOf` and the `<Class>Family` name refusal get
  *⚠ BREAKING* lines with their action (`lead-fixed: F-W21`); F-W20 and F-W22 become todos in
  `tasks.md` *Open issues* (R-0012).
- **D-33** (open issue 1, P-0004) `generic-write-contract` was archived before this change, with
  "a write may name the route's class or one of its subclasses" in `rp-service-api` "A read body
  goes back unchanged". This change's delta MODIFIES that requirement: a create may name a
  subclass, a replace only the stored class (DEC-3); its scenarios are unchanged.

### Final review findings under the floor

- F-W1 DEC-7 drops a slot the route's own class has when a subclass declares it differently (for
  example a range narrowed by `slot_usage`): a filter that worked stops (400). DEC-7 as decided;
  for the owner: keep the route class's own slots always (recommended), or a BREAKING line.
- F-W23 `family_kinds` re-implements `concrete_class_names` with another mixin rule (the helper
  todo).
- F-S1 / F-W20 the TypeScript family excludes mixin users, the server includes them (the todo).
- F-S2 the base requirement "Listings are filtered and paged" still says "the type's slots".
- F-S21 a replace with a transformer reads the graph three times; a batch of N replaces opens N
  planning sessions.
- F-S22 `Listings._family` is recomputed per plan, uncached.
- F-S23 `families()` recomputed per module at generate time.
- F-S24 the `family_listable_slots` docstring says "first class by name"; the code prefers the
  class's own slot.
- F-S25 closed by D-31.

### Stage 2 findings under the floor

- S2-W2 no row for the 404-before-parse of `_replace_class` on a route with descendants.
- S2-W3 the batch replace rows assert the top status and class only, not `results[0].status` nor
  the refused operation's index.
- S2-S1 T8 calls the private `_replace_class`; a route-level read count would test the requirement
  through the public interface.
- S2-S2 `http-api.adoc` says a body with no `type` is read as the stored class: true of JSON; a
  JSON-LD body always carries `@type`.

### Stage 1 findings under the floor

- S1-W1 no green `make check-all` on the head: the T3 run after the fix pass is that run.
- S1-W2 `http-api.adoc` says a read goes back unchanged, which a subclass's read cannot until
  stage 2: stage 2 (task 2.3) makes it true; no interim text.
- S1-W4 scenario-map rows of stage-2 scenarios point at `xfail` tests: they pass in stage 2.
- S1-W5 the listing golden of `test_term_models` was edited by hand (no make target writes it):
  the edit equals `rendered()` (checked); a refresh target is a follow-up.
- S1-W6 three entrypoint sites choose the rendered class: stage 2 reuses them; one `Documents`
  method is a follow-up.
- S1-W7 the family is derived in three places (D-15): a todo in `tasks.md` *Open issues*.
- S1-S8 two T1 tests could be one: kept, each asserts one representation.

## Algorithm / approach

Worked example 1 (stages 1, 2). Tenant T stores `m1` at `T/magazines/m1`, typed `SpecialIssue`,
`label` *Winter*, `theme` *snow*, version v1; `Magazine`'s family is {Magazine, SpecialIssue}.

- `GET …/magazines/m1` → `{"id": …, "type": "SpecialIssue", "label": "Winter", "theme": "snow"}`.
  Today: `{}`. `GET …/magazines` lists `m1` so. Today: absent.
- `POST …/magazines` `{"type": "SpecialIssue", "label": "Spring", "theme": "rain"}` → 201 at
  `…/magazines/<id>`. Today: 422.
- `PUT …/m1` (v1) `{"id": …, "label": "Spring"}` → 200, still `SpecialIssue`. Today: re-typed
  `Magazine`. With `"type": "Magazine"` → 422. Today: 200, re-typed.

Worked example 2 (stage 3). T also holds `m2`, a plain `Magazine`. `GET …/magazines?theme=snow` →
`[m1]`; `?absent=theme` → `[m2]`; `?sort=theme` → `[m2, m1]`. Today: 400 each. The OpenAPI's
`POST /…/magazines` body is `anyOf [Magazine, SpecialIssue]`, `books` still `Book`. `books.ts` ends
with `export type MagazineFamily = Magazine | SpecialIssue;`.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Render or frame with the route's class | `stored_class(cls, types)` | The route class's frame answers `{}` for a subclass |
| Make `served_class` answer the subclass | `served_class` = the route; `stored_class` = the rendering | The cascade check needs the served root |
| Relax `_settled` for the replace | Read the replace body as the stored class | A replace would move the class down (DEC-3) |
| Edit the component schemas for the alternatives | Compose `anyOf` in `AggregateOpenApi` | The components are one per class, generated |
| `oneOf` or a discriminator | `anyOf` | A `Magazine` body matches both; `type` is optional (DEC-8) |
| Type a disagreeing slot by one class | Leave it out (DEC-7) | The same filter would change meaning |
| Change the generator in a shared worktree | The builder's own worktree, `make generate` | Every generator file is an `rp-manifest` input |

## Error matrix

| Failure mode | Detected by | Handling |
|---|---|---|
| Stored subclass read, listed, a member | `stored_class` | rendered as the subclass |
| Two unrelated leaves of the family in one aggregate's types | `stored_class` | the first by name |
| A member of no served class's family | `served_class` | `StoredDataInvalid`, as today |
| Create naming a descendant (`type`, `@type`) | `_settled` (`creating`) | 201 at the route's IRI (DEC-6) |
| Create or replace naming an unrelated class | `_type_of` | 422, as today |
| Replace body with no `type` | `_typed` with `kind` | stored as `kind` (DEC-2) |
| Replace naming an ancestor or sibling / a descendant of `kind` | `_type_of` / `_settled` | 422, unchanged (DEC-3) |
| No aggregate at the IRI (route with descendants) | `_replace_class` | 404 before the body is parsed |
| Class changed between pre-read and replace | version | `Conflict` |
| Batch `POST` or `PUT` of a subclass | `_plan` | as the single route; refusal with the operation's index |
| JSON-LD write of a subclass with a transformer | `framed_body` | framed as the subclass (P-6) |
| Filter or sort on a family slot | `family_listable_slots` | applied; members lacking it: no match / `absent` matches / first (D-7) |
| Filter on a slot the family disagrees on | DEC-7 | 400 `bad-query`; not in the OpenAPI |
| Filter on a slot of no class of the family | `_slot` | 400, as today |
| `<Class>Family` clashes with a declared name | D-9 | `SchemaGenerationError` naming both |
| Route or module with no descendant | `len(family) == 1` | answers, document and generated files unchanged |

## Risks / Trade-offs

All proposed, owner to confirm (R-0002: from this task's context).

- **RISK-1 Stage 2 of `generic-write-contract` merges differently** (likely, low). Task 1.0
  re-reads F-2, F-9; the merged names win, a delivery decision.
- **RISK-2 The toy class ripples** into counts, IRI types, goldens (medium, low). Task 1.1 reviews
  the generated diff (additions only); a generator check refusing it: DEC-4 (c), a delivery decision.
- **RISK-3 The listing query changes on every store** (`VALUES`; low, medium). T5 on Fuseki;
  `make test-containers` in stage 1.
- **RISK-4 The served OpenAPI changes for routes with descendants** (a consumer's generated client
  sees `anyOf`; likely for such a consumer, medium). CHANGELOG *Added*; routes without descendants
  byte-identical (T11).
- **RISK-5 The contract test explores more bodies** (`tests/unit/api/test_contract.py`,
  schemathesis on `anyOf`; medium, low). Run in task 3.3; a slow or flaky case goes to the lead.
- **RISK-6 A consumer already declares `<X>Family`** (low, medium). D-9 refuses it by name at
  generate time; the consumer renames.
- **RISK-7 `served_class` widens**; **one more read per replace** with descendants; **a client
  re-typing on purpose** (DEC-3) (low, low each). Accept; CHANGELOG BREAKING line.
- **RISK-8 Other open changes edit `aggregates.py`, `router.py`, `listing.py`, `openapi.py`**
  (likely, low). Whoever merges second rebases; generated files are regenerated, never hand-merged.

## Tests

Unit tier on the toy service and the fakes unless named; each written first and run red. Fixture:
a `SpecialIssue` at `kit.iris.mint_aggregate(tenant, "magazine", "magazines")`, triples
`kit.documents.expand({"id": iri, "label": "Winter", "theme": "snow"}, SpecialIssue)`, written by
`kit.session(tenant, principal)` `add_graph`; a plain `Magazine` beside it for stage 3. Today's
result in brackets. Route tests in `tests/unit/api/test_subclass_under_parent_path.py` (new) unless
named.

| Id | Stage | Proves |
|---|---|---|
| T1 | 1 | Read → `type` `SpecialIssue`, `theme` [red: `{}`]; JSON-LD and Turtle the same triples |
| T2 | 1 | Listing lists it as a `SpecialIssue`, `total` counts it [red: absent]; `?label=Winter` finds it; `GET /books` unchanged |
| T3 | 1 | A `Shelf` naming it (its `member_class` admits a magazine) lists it as a `SpecialIssue` [red: `StoredDataInvalid`] |
| T4 | 1 | `stored_class` rows; `served_class([SpecialIssue])` → `Magazine` (`tests/unit/api/test_documents.py`) |
| T5 | 1 | The `magazines` listing holds a `SpecialIssue` on Fuseki (`tests/integration/api/test_listing.py`) |
| T6 | 2 | Create naming it (JSON, JSON-LD, batch) → 201/200, rendered as it [red: 422]; no `type` → `Magazine`; `type: Book` → 422 |
| T7 | 2 | Replace r1 no `type` → still `SpecialIssue` [red; **the #540 row**]; r2 with `theme` [red: 422]; r3 `type: SpecialIssue` [red: 422]; r4 `type: Magazine` → 422 [red: 200]; r5, r6 guards on a `Magazine`; r1, r4 as a batch |
| T8 | 2 | `_replace_class` opens no session for `Book` |
| T9 | 2 | A transformer on `Magazine` runs on T6's create and T7 r1, sees `theme`; a JSON-LD create framed as `SpecialIssue` [red: `{}`] (`tests/unit/api/test_write_transformers_route.py`) |
| T10 | 3 | `?theme=snow` → `[m1]`, `?theme~=sno`, `?absent=theme` → `[m2]`, `?sort=theme` → `[m2, m1]` [red: 400]; `family_listable_slots` keeps an agreeing slot, drops a disagreeing one (a test-local view, two descendants) (`tests/unit/persistence/test_listing_family.py`, new) |
| T11 | 3 | OpenAPI: `magazines` bodies, answers and items `anyOf [Magazine, SpecialIssue]`, a `theme` filter referencing `SpecialIssue`, `theme` in the sort enum [red]; `books` unchanged (`tests/unit/api/test_openapi.py`); golden rewritten |
| T12 | 3 | Generator: `MagazineFamily` in `books.ts`, none for `Book`; a declared `MagazineFamily` refused (`tests/generator/unit/test_ext_typescript.py`); goldens regenerated |

Rewritten: assertions of `tests/unit/persistence/test_listing_query.py` on the query text, for
`VALUES` (task 1.4; unit lane, still the query's shape). Stage 1's red T6/T7 rows carry
`xfail(strict=True)` until stage 2 (tasks.md 1.1).
