# Q&A record of replace-keeps-its-class (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the answer the planner recommends and its evidence; every answer is a `DEC-` of
`proposal.md`, `status: proposed — owner to confirm`. A different answer re-opens the PLAN, not
the EPIC, unless it is marked as a re-shape. Code read on `develop` at `6d5187e5`; the stage-2
branch of `generic-write-contract` read (not changed) at `4f86cd58`.

## Probes (2026-11-30, read-only, the toy's generated artefacts, no pytest lane)

The toy has no concrete served class with a subclass, so the probes re-parent `Pamphlet` under
`Magazine` in a test-local schema view, as `tests/unit/api/test_documents.py` `nested_documents`
does, and call `Documents` directly (script in the planner's scratch space, not kept).

- **P-1** `Documents.parse` of `{"label": "x"}` (no `type`) for the class `Magazine`, create and
  replace: the root is typed `lib:Magazine`. The default type of a JSON body is the route's class
  (`documents.py` `_typed`, l.297).
- **P-2** The same with `"type": "Pamphlet"`: `InvalidBody: the body must be a Magazine`, create
  and replace. `_type_of` accepts a descendant (l.311-322), then `_settled` asks the root to carry
  the route class's own `rdf:type` (l.471-472).
- **P-3** A graph typed only `lib:Pamphlet`, framed with `Magazine`'s frame (`Documents.frame`, what
  a single read through the parent's path uses: `router.py` l.316): `{}`. `serves(Magazine,
  [Pamphlet])` is `True`, so `_require_class` lets the read, the replace and the delete through.

So, by reading and by P-1, a replace through the parent's path of a stored subclass with no `type`
is parsed as the parent, passes `_require_class` (`aggregates.py` l.57-64, l.146) and is stored
by `replace_graph` as the parent: the issue's behaviour, not yet run end to end (task 1.1 does).
P-2 and P-3 are further defects of the same setting, outside the issue (Q-1).

How such an aggregate comes to exist: the hard check lets a concrete subclass of a root with an
`rp_path` have none of its own (`rdf_persistence_generation/checks/hard.py` `_inherited_path`,
l.259-269); it is then served only through its parent's path (`served_roots` lists classes with
their own `rp_path`; `_require_class` accepts the family). The default IRI template
`{tenant}/{rp_path}/{id}` puts a subclass with its own path at another IRI than the parent's path
reads, and P-2 refuses a create naming the subclass, so today such an aggregate is written by the
consumer's own code (a session write at the IRI of the parent's path).

## Round 1 (2026-11-30)

**Q-1 What does this change fix: the replace only, or the whole parent's path for a subclass?**
- a. The replace only (the issue): a replace never changes the stored class. P-2 and P-3 go to a
  new issue.
- b. The parent's path serves a subclass whole: a read frames it with its own class (P-3, single
  read and listings), a create may name it (P-2), a replace keeps it. SMALL, not TINY: the read
  side touches the single read, the listing and the member routes.
- c. Refuse: a generic replace or delete of an aggregate whose stored class is a strict
  descendant of the route's class answers 409 or 422; a subclass under its parent's path stays
  read-only to the generic routes.
**Recommended: a.** It keeps the owner's TINY appetite and removes the one silent data loss; P-2
and P-3 are loud (a 422, an empty body), so they wait for their own change without harm growing.
c would refuse writes the consumer's adapters send today. → DEC-1.

**Q-2 A replace whose body names no `type`, of a stored subclass: keep the stored class or refuse?**
- a. Keep the stored class: the body is read as the class the aggregate is stored as.
- b. Refuse with 422 `invalid-body`, naming the ambiguity, when the route's class has
  descendants and the body names none.
**Recommended: a.** The stored class is not ambiguous: the store holds it. The first consumer's web
adapters strip `type` before a replace (`generic-write-contract` F-13), so b would refuse their
every replace of a subclass; a replace replaces the content of the aggregate the path names, not
its identity. → DEC-2.

**Q-3 A replace whose body names a class of the family other than the stored one (an ancestor, a
descendant, a sibling)?**
- a. Refuse, 422 `invalid-body`: a replace never changes the class. A class change is a delete
  and a create.
- b. Accept: an explicit class is not a silent change.
**Recommended: a.** The class decides the IRI's `{type}` under some IRI policies, the shapes, the
consumer's validators and transformers and the events; changing it under a version bump of a
replace would bypass all of them. Today an explicit ancestor (`type: Magazine` on a stored
`Pamphlet`) is accepted and re-types: a behaviour change, named in CHANGELOG. → DEC-3.

**Q-4 Which toy class proves it?**
- a. A toy model addition: `SpecialIssue` `is_a: Magazine`, no `rp_path`, one optional slot of its
  own `theme`; `make generate` (generated inputs, goldens).
- b. No model change: re-parent `Pamphlet` under `Magazine` in a test-local view, as
  `nested_documents` does; tests at the `Documents`/`Aggregates` level only, no route test, no
  batch test, and `Pamphlet` keeps its own path, unlike the issue's case.
- c. A schema of the test's own, generated into a temporary folder, as
  `tests/unit/api/test_replace_internal_values.py` does: no toy change, but tests at the
  `Aggregates` level over a tenancy double, the generator run in the test, and no route test.
**Recommended: a.** The issue asks for a toy class served under its parent's path; the route and
the batch are where the defect shows; the follow-up issue (Q-1) needs the same class. The cost is
one `make generate` in the lead's own worktree. → DEC-4.

## The owner's answers (2026-11-30, relayed by the coordinator)

- **Q-1: changed to b.** "Fix all three defects. The parent's path handles a stored subclass
  fully: read (no more `{}`), listing, create naming the subclass (no 422; align with
  generic-write-contract's delta 'a write may name the route's class or one of its subclasses'),
  and replace. Appetite becomes SMALL; re-shape stages and tasks, test-first per defect." Drop the
  new-issue todo; keep the todo to tell `generic-write-contract` about the contradiction if still
  relevant. This is a **re-shape of the EPIC** (appetite TINY → SMALL), logged here and in DEC-1.
- **Q-2: a**, as recommended. **Q-3: a**, as recommended (CHANGELOG notes the narrow break).
  **Q-4: a**, as recommended (the lead's task, in its own worktree).
- The build branch takes this repository's prefix `feat/`.

## Round 2: what the wider scope raised (2026-11-30, planner, owner away)

More facts read for the read side (`develop` at `6d5187e5`):

- **P-4** A listing matches the class exactly: `GRAPH ?graph { ?root a $target … }`
  (`persistence/services/listing.py` `_MATCHING`, l.76-80); `ListPlan.target` is one IRI
  (`rp_persistence_services.yaml` `plan_class`, l.273-278). A stored `SpecialIssue` is not listed
  under `magazines`.
- **P-5** The members route and the cascade delete resolve a member's class by `served_class`
  (`router.py` l.264, l.424), which only knows classes with an `rp_path`: a member typed only as a
  non-served subclass raises `StoredDataInvalid`.
- **P-6** Stage 2's `Documents.framed_body` frames a JSON-LD body with the route's class: a JSON-LD
  create of a subclass with a write transformer would be framed as `{}`, as P-3.

**Q-5 What does the parent's route publish about a subclass's own slots (listing filters and sort,
the OpenAPI, the served TypeScript)?**
- a. The route class's contract, as today: a filter or sort on `theme` on `/magazines` is 400
  `bad-query`; the OpenAPI and TypeScript of `Magazine` are unchanged. Reads and writes carry the
  subclass's slots.
- b. The family's: filters and sort take any descendant's slots, and the OpenAPI gives the route's
  bodies a `oneOf` per descendant (a generator change).
**Recommended: a.** b is a generator change and a new contract surface, beyond SMALL; nothing asks
to filter on a subclass slot yet. → DEC-5.

**Q-6 Which IRI does a subclass created through its parent's route get?**
- a. The route class's: `mint_aggregate(tenant, iri_type_of(route class), rp_path)`, as today.
- b. The subclass's own `{type}` (`iri_type_of(SpecialIssue)`).
**Recommended: a.** The route reads `/magazines/{id}` with the route class's `{type}`
(`Aggregates._types`); under a policy whose template holds `{type}`, b would mint an IRI the route
that created it cannot read back. → DEC-6.

## The owner's answers to round 2 (2026-11-30, relayed by the coordinator)

- **Q-5: changed to b.** "The whole family's slots: the parent's route accepts subclass slots in
  filters and sort, and the OpenAPI lists each subclass as an alternative body (generator
  change)." Plan it properly: which generator templates and modules change, the generated
  TypeScript and OpenAPI impact, how a filter on a slot only some members carry behaves, tests, and
  that every generator-package edit is an `rp-manifest` input. Re-size honestly (MEDIUM, a third
  stage for the contract). This is a **second re-shape** (SMALL → MEDIUM).
- **Q-6: a**, as recommended.

## Round 3: what the family contract raised (2026-11-30, planner, owner away)

Facts read on `develop` at `6d5187e5`:

- **P-7** The served OpenAPI is built at run time, not generated: `AggregateOpenApi`
  (`api/entrypoints/openapi.py` l.535-638) points every body and listing item at `_ref(cls.name)`
  (l.554), and its filter parameters at `_ref(cls.name, "/properties/<slot>")` (`_filter`,
  l.509-522), over `listable_slots(view, cls)` and `sort_keys` (`persistence/services/listing.py`
  l.168-194). The generator only writes the component schemas (`rdf_persistence_generation/
  components.py`), one per class, `SpecialIssue` included once it exists. So "each subclass as an
  alternative body" is a library change; no generator module changes for the OpenAPI.
  `tests/unit/api/test_openapi_served.py` holds the document to `golden/openapi/openapi.json`
  (`make refresh-served-golden` for a deliberate change).
- **P-8** The served TypeScript is one flat interface per class (`extensions/typescript.py`,
  `templates/typescript/module.ts.jinja`, imports `import type`), no `extends`, no route types and
  no `type` field (`generic-write-contract` DEC-10). The family can only be shown by a new generated
  type: that is the generator change.
- **P-9** The listing resolves a filter's or sort's slot on the route class only (`Listings._slot`,
  l.338-342: `BadQuery "{cls} has no slot …"`); equality and contains are triple patterns,
  `absent` a `FILTER NOT EXISTS` (`_root_patterns`, l.296-306). A component's
  `additionalProperties` is `false` and `SpecialIssue`'s `theme` is optional, so a body valid as a
  `Magazine` is valid as a `SpecialIssue` too.

**Q-7 A slot name the family's classes induce differently (range, multivalued, predicate)?**
- a. Left out of the family's filterable slots: a filter or sort on it is 400, as for any slot the
  route does not offer, and the OpenAPI does not list it.
- b. A generator hard check refuses the schema.
- c. Typed by the first class by name that induces it.
**Recommended: a.** No consumer schema is refused for a listing detail, the published parameters
are exactly those that work, and c would type the same filter differently as classes are added.
→ DEC-7.

**Q-8 How does the OpenAPI list the alternatives?**
- a. `anyOf` of the family's concrete classes, no discriminator.
- b. `oneOf` with a `discriminator` on `type`.
**Recommended: a.** `type` is optional (DEC-2), so a discriminator cannot decide a body without
one, and by P-9 a `Magazine` body matches both alternatives, which `oneOf` refuses. → DEC-8.

**Q-9 Does the generated TypeScript show the family?**
- a. Yes: per served class with concrete descendants, `export type <Class>Family = <Class> | …;`
  in the module declaring the class; a declared name equal to one is refused at generate time.
- b. No change: the interfaces exist, a client writes the union itself.
**Recommended: a.** The owner chose a published contract that shows the family (DEC-5); a typed
client then has it without hand-written types. → DEC-9.

**Q-10 What does `absent=<slot>` mean for a slot only some classes of the family have?**
- a. No value, whatever the class: a plain `Magazine` matches `absent=theme`.
- b. Only the aggregates whose class has the slot and no value.
**Recommended: a.** One rule for every slot ("no value"), the same query as today; b needs a type
condition per filter. → DEC-10.
