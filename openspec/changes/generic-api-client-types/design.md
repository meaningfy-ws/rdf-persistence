# Design: generic-api-client-types

> Derives from: EPIC `generic-api-client-types` (`proposal.md`; issues #613, #633). Its DEC-1 to
> DEC-14 are cited, not restated. Planning decisions are D-n, each a heading (`design.md#d-1`, …).

## Context

Code facts (anchors at `6561fd18a`): [inputs/code-facts.md](inputs/code-facts.md); re-read after
task 0.1.

## Goals / Non-Goals

**Goals:** the spec deltas and `features/{referrer_labels,write_bodies}.feature`; stage 1 the
labels (#633), stage 2 the write forms (#613). **Non-Goals:** the EPIC's No-gos.

## Decisions

### D-1

**The referrer's label** (DEC-6). `rp_collaboration_services.yaml`: a new slot `referrer_label`
(`range: string`, optional, "The label the referrer's root states, when asked"), on `Referrer`
(task 1.1 regenerates).

### D-2

**One read for many roots** (DEC-7). `Session.root_texts(iris: Sequence[str], predicate: URIRef)
-> dict[str, str]`, beside `root_values`:

```
READ_ROOT_TEXTS = "SELECT ?s ?o WHERE { VALUES (?s ?g) { $pairs } GRAPH ?g { ?s $predicate ?o } }"
```

`$pairs` is `(<iri> <graph of iri>)` per distinct IRI (`self._graph`). The answer maps each IRI to
the lexically smallest `str(o)` among its literal values; an IRI with none is not a key. No IRIs:
`{}` and no query. No access check (as `heads`): the caller passes only IRIs it may show.

### D-3

**The route** (DEC-5, DEC-7, DEC-8). `referrer_query(params) -> tuple[bool, ListRequest]` in
`router.py`, shaped as `member_query`: the `with` values must be `[]` or `["label"]`, else
`BadQuery("with is label, given once")`; the rest goes to `page_request(…, REFERRERS_REFUSAL)`.
`DocumentApi.referrers`: parse first (400 before any read); `_require_stored` as today; inside the
collaboration block, `listed = await collaboration.referrers(iri)`, `page = items[offset:offset +
limit]`, then, when labelled, `labels = await collaboration.session.root_texts(sorted({r.referrer
for r in page}), self._label)` and each item `r.model_copy(update={"referrer_label":
labels.get(r.referrer)})`. `self._label`: the `label` slot's IRI, computed once in `__init__`.

### D-4

**The OpenAPI parameter.** `AggregateOpenApi.referrers()` adds, before `_PAGING`,
`_query("with", Schema(type="string", enum=["label"]), "Also each referrer's label, read for this page.")`.

### D-5

**The annotation** (DEC-2). `rp_core.yaml`: `RpAnnotation.rp_derived`, description starting
"Class annotation" (so the UML converter takes it, code-facts). `schema_structure.py`:
`derived_slots(view, name) -> tuple[str, ...]`, the names in the `rp_derived` of `name` and its
`is_a` ancestors (mixins left out), sorted, deduplicated; `write_form(name) -> str` (`f"{name}Write"`),
the one source of the suffix; `write_set(view, folder) -> list[str]`, the set W of D-6, read by the
generator and the service alike. The hard check (`checks/hard.py`): `rp_derived` joins
`PATTERNED_ANNOTATIONS`, `pattern_of` giving `^[a-z][a-z0-9_]*( [a-z][a-z0-9_]*)*$` (the
converter's `_value_problem` reads the same); rule `ANNOTATION` also refuses a name that is no
induced slot of the class, the identifier, `internal` or bookkeeping, and a class that is no
client-written served root nor an `is_a` ancestor of one. A new rule `WRITE_FORM`: no class, and no
reserved served type (the names `_clashes` reserves, e.g. `PlannedWrite`), is named
`write_form(x)` for `x` in W, nor `<Root>WriteFamily` for a root in W.

### D-6

**The write components** (DEC-3, DEC-12). The write set W of a schema: for every root of
`served_roots(view)` that is not service-written, `family(view, root, concrete=True)`
(`schema_structure.py`, not `listing.family_kinds`); then, to a fixed point, every class an induced
slot of a class in W ranges over when the slot `is_owned` or `view.is_inlined` (not `linkml:Any`);
then only the classes of `own_classes(own_schemas(view, folder))`: a slot over a toolkit class (the
toy's `MembershipRule`) keeps that class. `components.py`: for each name in W, a deep copy of
its trimmed component, titled `"<title> (write)"`, `required` less the identifier and
`derived_slots`, each `$ref` (direct or under `items`) to a class of W pointed at its write form;
the entry is dropped when `required` is empty. Sorted into the file with the rest.

### D-7

**The write interfaces** (DEC-3, DEC-12). `ToolkitTypescriptGenerator`: for each class of W the
module declares, a `TsInterface` named `write_form(name)`, doc `/** The body of a create or
replace of a <name>: the service mints the id and derives <slots>. */` (the clause on `<slots>` only
when there are some), with the fields of `_interface`, each `optional` when not `required`, or the
identifier, or derived; a range in W is typed `write_form(range)`. Each family of a root in W gains
a `TsUnion` `<Root>WriteFamily` of the kinds' write forms; no other family does. `module_of_type` and `_imports` map each write name to its class's module, so a
nested write form across modules is imported.

### D-8

**The served document and the start** (DEC-3, DEC-4). `ServiceKit` keeps `schema_folder =
schema.parent` and `write_set = write_set(view, schema_folder)`, computed once. `AggregateOpenApi`
takes `write_set`: per kind, `_ref(write_form(kind))` when the kind is in it, else `_ref(kind)`;
`self._write` is that for one kind, else `anyOf`; `create()` and `replace()` take
`request=_body(self._write, documents=True)`; answers keep `self._schema`. `component_roots` adds
`write_form(name)` for each name of `kit.write_set`. `ServiceKit._write_transformers`,
after building the registry: for each name in `written` and each of its kinds, `slots =
derived_slots(view, kind)`; when `slots` and not `registry.select(kind)`:
`ValueError(f"{kind}: no write transformer derives {' '.join(slots)}")`.

### D-9

**Build order, rebase.** Task 0.1 waits for `collections-of-route` (DEC-11; shared files:
code-facts, *Shared*). A conflict in a generated file or golden is never merged by hand: take
`develop`'s side, run `make generate` and the refresh targets again. Docs: tasks 1.5, 2.7.

## Algorithm / approach

**Worked example 1, labels.** Toy tenant T; author a1 named by books b1 "Dune" and b2 "Emma"
(`written_by`) and by a comment c1's references; Bob may not read b2.
- Ada: `GET /…/T/authors/a1/referrers?with=label` → `[b1 "Dune", b2 "Emma", c1]` (c1 has no
  `referrer_label`), `total` 3. Bob: `[b1 "Dune", c1]`, `hidden_count` 1; "Emma" is nowhere.
- `limit=1&offset=1&with=label` → `[b2 "Emma"]`: `root_texts` gets `[b2]` only.
- Queries: those without `with`, plus exactly 1. `with=class` → 400 before any read.

**Worked example 2, write forms.** A copy of the toy whose `Book` carries `rp_derived: label`:
`Book.required` stays `[id, label]`; `BookWrite.required` is absent (none left), its `chapters`
items `$ref` `ChapterWrite` (no `required`), whose `notes` are `NoteWrite`. In the toy itself `BookWrite.required`
is `[label]`; the TypeScript `BookWrite` has `id?`, `label?`, `chapters?: ChapterWrite[]`. Served without a transformer for `Book`: the start fails with
`Book: no write transformer derives label`.

Idempotent.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Label inside `Collaboration.referrers`, or per referrer | one `root_texts` per page (D-3) | one query bounded by `limit` (DEC-7) |
| Re-check `read` before labelling | label only the page's items | a shown comment would lose it (DEC-8) |
| Drop `required` from `Book`'s own component | a separate `BookWrite` | reads always carry `id` and `label` |
| Read `rp_derived` from the transformer registry | `derived_slots(view, …)` | DEC-2: one source, reaches TypeScript |

## Error matrix

| Failure mode | How it is detected | Expected handling | Test |
|---|---|---|---|
| `with` other than `label`, or given twice | `referrer_query` | 400 `bad-query`, no read | T3 |
| A listed referrer states no label (a comment) | `root_texts` has no key | item without `referrer_label` | T2, T3 |
| A referrer deleted between the listing and the label read | no row | item without `referrer_label`; `total` unchanged | T2 |
| A referrer states two labels | `root_texts` | the lexically smallest | T2 |
| An empty page with `with=label` | no IRIs | no query | T3 |
| Fuseki reads the query unlike the fake | T12 | fix the text | T12 |
| A hidden referrer | not in `listed.referrers` | never labelled (DEC-8) | T3 |
| `rp_derived` with an unknown slot, `id`, an internal slot, a bad form, or on a service-written root | hard check | generation fails naming class and value | T6 |
| A class named `BookWrite` beside a served `Book`, or a root `Planned` (`PlannedWrite` is served) | `WRITE_FORM` | generation fails naming both | T6 |
| A derived class with no transformer | `_write_transformers` | start refused, `ValueError` (DEC-4) | T9 |
| A consumer's components file predates this release | `component_schemas` | `KeyError` at start (RISK-1, DEC-13) | none: unchanged code |
| A served kind outside W (another folder's schema) | not in `kit.write_set` | its body stays the class; no dangling `$ref` | T10 |

## Risks / Trade-offs

All decided by the owner on 2026-12-01, as recommended.

- **RISK-1** A consumer upgrades without `make generate`: its start fails (no write forms).
  Breaking; DEC-13 sets the release.
- **RISK-2** A consumer class named `<X>Write`: generation fails. Low. Do: `WRITE_FORM` names it.
- **RISK-3** `collections-of-route` unmerged at stage start. Do: task 0.1, D-9.
- **RISK-4** A transformer that does not set a required derived slot: 422 though the contract says
  optional. Likely low. Accept (the transformer's contract).
- **RISK-5** A `with` that got 400 now gets labels. Accept.
- **RISK-6** The goldens grow by one write form per class of W. Accept; task 2.4 reads the diffs.
- **RISK-7** A toolkit class held by a write form keeps its own form (D-6): an identifier there
  stays required. Likely low (none has one today). Accept.

## Tests

Tier unit unless named; each written first and seen red.

| Id | Proves | File |
|---|---|---|
| T1 | `Referrer` dumps no `referrer_label` by default | `tests/unit/api/test_referrers_route.py` |
| T2 | `root_texts`: one query, none for none, smallest of two, an absent IRI, a non-literal | `tests/unit/persistence/test_session_root_texts.py` (new) |
| T3 | worked example 1, every line; an empty page reads nothing (queries counted on the fake store) | `tests/unit/api/test_referrers_route.py` |
| T4 | the `with` parameter on every referrers operation | `tests/unit/api/test_openapi.py` |
| T5 | `derived_slots`: own, inherited by `is_a`, not from a mixin | `tests/unit/schema/test_derived_slots.py` (new) |
| T6 | the hard check's refusals (D-5) and acceptance of `rp_derived: label`; a UML tagged value converts | `tests/generator/unit/test_hard_check.py`, `tests/generator/unit/test_uml_rules.py` |
| T7 | worked example 2 on the toy and on the copy (a `Run` into `tmp_path`); a body with no `id` or `label` valid against the copy's `BookWrite` (`jsonschema`) | `tests/generator/unit/test_openapi_components.py` |
| T8 | write interfaces, `MagazineWriteFamily`, the copy; `tsc --strict` via the golden lane | `tests/generator/unit/test_ext_typescript.py` |
| T9 | the copy refused at start without a transformer, started with `label_from_author` | `tests/unit/api/test_write_forms.py` (new) |
| T10 | bodies name write forms, answers the class, `component_roots` lists them; a kind outside W keeps its class | `tests/unit/api/test_openapi.py` (three tests rewritten) |
| T11 | the served scenarios of both features (the generation ones are T6, T7) | `tests/feature/test_referrer_labels.py`, `tests/feature/test_write_bodies.py` (new) |
| T12 | `root_texts` on Fuseki (integration) | `tests/integration/store/test_collaboration.py` |

Rewritten, unit lane still: `test_a_book_is_created_and_replaced_with_the_json_or_json_ld_body`,
`test_the_magazines_bodies_answers_and_items_are_any_of_the_family` (l.537) and
`test_a_route_without_subclasses_names_its_class_alone` (l.564) expect write forms for the bodies;
they still prove both media types, the family's answers and the books' lone class.

## Open Questions

None; DEC-1 to DEC-14 and RISK-1 to RISK-7 decided by the owner on 2026-12-01.

## Delivery decisions

### D-10

**Task 0.1: the anchors after `collections-of-route`** (lead, 2026-12-01, on `develop` at
`148a6d6f0`, #642 merged). Every anchor of `inputs/code-facts.md` that stage 1 reads still holds;
only line numbers moved. `router.py`: `REFERRERS_REFUSAL` l.105, `member_query` l.177,
`DocumentApi.referrers` l.328-354 (its collaboration block now sits after the session block, as
`collections` l.356-384 does; `collaboration.session` exists, used by `transitions`), `_require_stored`
l.411. `openapi.py`: `_query` l.289, `_PAGING` l.296, `self._schema` l.560-564, `create` l.605-619,
`referrers` l.643-652, `replace` l.676-692, `component_roots` l.737, `install_openapi` l.878.
`session.py`: `READ_ROOT_VALUES` l.152, `_graph` l.700, `root_values` l.850, `heads` l.876.
The new `…/collections` route reads with `page_request` and `heads` as D-3 does; the bet holds and
no decision changes. Stage 2's anchors are re-read at its start (`make reindex`, tasks.md §2).

### D-11

**D-2 kept after a HIGH impact on `Session`** (lead's choice, the owner having asked for "the most
elegant and robust", 2026-12-01). GitNexus rates `Session` HIGH (23 direct dependents, 53 in all;
`DocumentApi.referrers` and `AggregateOpenApi.referrers` LOW). The owner asked for a re-plan; the
options were: D-2 as planned; `root_values` once per referrer (up to `limit` queries, breaks DEC-7);
widening `root_values` to many IRIs (edits a method four call sites use); a new reader class beside
`Session` (new wiring through `ServiceKit` only to avoid the class). Every store read goes through
`Session`, so D-2 is the one shape that keeps DEC-7, edits no existing method and adds no wiring;
the rating counts the class's users, none of which an added method can break. Guard: task 1.2's
acceptance (no other `Session` method changes) and the stage review's L2+L3 pass name `Session` as
a focus.

### D-12

**No Serena for builders this stage** (lead, 2026-12-01). The session started in the main checkout,
so Serena reads it, not the worktree (`develop/agents.adoc#serena-worktree`). Builders read with
Read and Grep and edit with Edit, every path absolute under the stage worktree.

### D-13

**The referrers refusal names `with`** (lead, 2026-12-01). `REFERRERS_REFUSAL` says "only limit and
offset are taken", which `with=label` makes untrue. It becomes "the referrers of an aggregate are
listed by IRI and slot; only with, limit and offset are taken", as `member_query`'s text names
`deep`.

### D-14

**Stage 1's pre-PR change check** (lead, 2026-12-01). GitNexus `detect_changes` against
`origin/develop` rates the stage critical (78 symbols, 412 affected). Outside generated files and
the spine, the changed symbols are the planned ones only: `Session.root_texts`, `READ_ROOT_TEXTS`,
`referrer_query`, `REFERRERS_REFUSAL`, `WITH`, `WITH_LABEL`, `DocumentApi.__init__`,
`DocumentApi.referrers`, `AggregateOpenApi.referrers`; the rating comes from the fan-in of their
classes, the same as D-11's. No existing behaviour changes without `with=label`. T12 first ran red
on Fuseki through a test defect (it appended to the `Graph` `to_triples` returns); the lead fixed
the test, not the query (`lead-fixed: T12`).

### D-15

**Stage 1 review, under the floor** (lead, 2026-12-01; L2+L3 pass, no Critical finding, so no fix
pass). Rejected, one line each:
- W1 `tests/unit/api/test_referrers_route.py` T3 repeats the feature tier T11 on the same toy
  service: under the floor; the PLAN asked for both (T3, T11). Follow-up: the full review after
  stage 2 decides which tier keeps them.
- W2 `docs/modules/ROOT/pages/architecture/index.adoc:232` does not list `Session.root_texts`
  among the session's generic reads: under the floor; carried into task 2.7's docs.
- S1 the comment's missing label is asserted as `None`, not as an absent JSON key: under the
  floor (`model_response` dumps with `exclude_none`, T1 covers the model).
- S2 `scenario-map.csv`: `test_an_absent_iri_is_not_a_key` maps to a scenario, not the
  requirement: under the floor; corrected when the rows were restored after the rebase (D-16).
- S3 `router.py` reaches through `collaboration.session` to label: under the floor; D-3 decided
  the shape.

### D-16

**Rebase onto `framing-and-context-fixes`** (lead, 2026-12-01, #660 merged first as the owner
ordered). Two generated manifests conflicted; per P-0003 and D-9 the rebase took `develop`'s side
(`git rebase -X ours`), then `make generate`, `make refresh-snapshot`, `make refresh-surface` and
`make refresh-served-golden` regenerated them. That option also dropped the stage's scenario-map
block (both changes appended at the file's end); the lead restored the rows, with S2 of D-15
corrected. Every other stage 1 change was checked present after the rebase. A second rebase
onto #665 (docs and `CHANGELOG.md` only, no manifest input) applied cleanly; CI re-ran the gates.

### D-17

**Stage 2 start: anchors, impact, tools** (lead, 2026-12-01, on `develop` at `dda336f8c`).
Every #613 anchor of `inputs/code-facts.md` still holds; only line numbers moved. `openapi.py`:
`self._schema` l.560, `create` l.605, `replace` l.683, `component_roots` l.744, `install_openapi`
l.885. `components.py`: `_shown_properties` l.135, `_trimmed` l.150, `render` l.223.
`documents.py` `_root` l.680. `kit.py` `_write_transformers` l.330 (it already takes the schema
`folder`, which D-8's `write_set` can reuse). `aggregate_validators.py` `select` l.585.
`rp_core.yaml` `rp_dependent_on` l.369. `hard.py` `SLOT_NAME_PATTERN` l.85, `pattern_of` l.228.
`typescript.py` `range` l.97, `_interface` l.137. The bet holds; no decision changes.
GitNexus impact (the worktree's own index; the name `rdf-persistence` resolves to the main
checkout's stale index, so it is queried by path): `AggregateOpenApi.create`, `component_roots`,
`ServiceKit._write_transformers`, `ToolkitTypescriptGenerator._interface` LOW; `components.render`
UNKNOWN (no resolved caller), by text search one production caller (`steps.COMPONENTS_STEP`) and
two test files: LOW. The session started in the stage worktree's parent checkout, so the lead
activated the worktree in Serena; builders may use Serena (unlike D-12).

### D-18

**Task 2.1 as built** (lead, 2026-12-01). `write_set` and `derived_slots` live in
`schema_structure.py` as D-5 says; `linkml:Any` is a private constant there, since the library
never imports the generator's `ANY_CLASS_URI`. The UML converter already takes `rp_derived` (its
pin in `tests/generator/unit/test_uml_toolkit.py` gained the name; `lead-fixed: 2.1 pin`).

### D-19

**Where `rp_derived` may stand** (lead, 2026-12-02, a builder's question on task 2.2). D-5's
"a client-written served root nor an `is_a` ancestor of one", read literally, refuses a served
subclass with no path of its own (the toy's `SpecialIssue` under `Magazine`), though it is a
client-written aggregate root (the spec's words) with its own write form. The hard check takes any
class of `family(view, root)` of a client-written served root (abstract descendants included) and
the root's `is_a` ancestors; a part (`Chapter`) and a service-written root stay refused. The write
family's name is built from `write_form` (`f"{write_form(name)}Family"`), the suffix's one source.
The first 2.2 report wrote the tests after the code (no red run); trigger T1: the builder was sent
back to add the `SpecialIssue` case red first.

### D-20

**Tasks 2.3 and 2.4 as built** (lead, 2026-12-02). Under the floor, one line each:
- 2.3 dropped the planned "every class component of the toy is byte-identical" test (`make
  generate` rewrites the committed file it would compare against); the builder compared the 76
  class components against `HEAD` once (all equal, 15 `*Write` keys added) and kept
  `test_a_class_component_never_points_at_a_write_form`, written after the code.
- 2.4's `test_a_family_of_a_service_written_root_has_no_write_family` was green first: a negative
  case of D-7, not a red-first test.
- The write set covers every client-written class of the toy's folder, so `audits.ts` and
  `books_activities.ts` gain write forms beside `books.ts` (RISK-6, accepted). The goldens gained
  lines only; `make typecheck-ts` and `make typecheck-openapi-ts` pass on them.

### D-21

**Stage 2's first full gates** (lead, 2026-12-02, `make check-all` at `8731ed6b8` after the rebase
onto `1cb627fd7`, which brought docs and spine only: 10582 passed, 2 failed, 1 xfailed, 2034 s with
`make check-types`; `make check-types` green). Both failures were the stage's:
- `test_technical_split`: `typescript.py` copied a write field with `model_copy(update=…)`, which
  skips validation; it now uses `replaced()` (`lead-fixed`, 9a51fd781).
- `test_library_tests_stay_apart`: `tests/feature/test_write_bodies.py` ran the generator, and the
  list of library tests that may (`TOOL_USERS`) is fixed at eleven, "a twelfth is a decision". The
  lead's choice: not a twelfth entry, but the two generation scenarios of `write_bodies.feature`
  ("A derived label is not asked" and the outline of refusals) move, text unchanged, to the
  generator's own feature tier (`tests/generator/feature/write_forms_generation.feature`); the
  served scenarios stay in `tests/feature/write_bodies.feature`. Tasks.md 2.6 named one file; the
  scenarios and their sign-off are unchanged.

### D-22

**The full review's lens set** (lead, 2026-12-02). For this MEDIUM change the full review runs once,
over both stages, as the repository's rule sets it (P-0005; `develop/agents.adoc#challenge`,
overriding the skill's grouped default): L1, L2 and L3 as three single-lens passes, L4 and L5
together as one pass; the checker in parallel on stage 2.

### D-23

**The full review, decided** (lead, 2026-12-02). Results: L1 0 findings; L2 5; L3 4; L4+L5 7;
checker fail, 1. No Critical. The lead accepts five Warnings into the one fix pass, because two
lenses found the same drift independently, or a signed-off scenario clause is unproven, or the
review was asked to decide (D-15 W1):
- F1 (L3 W1 = L4+L5 W1): the client-written served roots are computed in three places
  (`write_set`, `hard._client_written`, `kit._write_transformers`); one function
  `client_written_roots(view)` in `schema_structure.py`, read by all three (D-6: W is one source).
- F2 (L4+L5 W3): "owned or inlined" decides both who joins W and which TypeScript field names a
  write form; one predicate `is_held(view, slot)` beside `_held_classes`, read by both.
- F3 (L2 W1): the clause "the SHACL shape of `Book` still requires `label`" of the scenario "a
  derived label" has no assertion; one step in the generator feature "A derived label is not asked".
- F4 (L2 W3, deciding D-15 W1): the four T3 tests of `tests/unit/api/test_referrers_route.py` that
  repeat feature T11 on the same stack are deleted (P-0048); the unit file keeps T1, the refusals,
  the read-right and route-shape cases.
- F5 (L4+L5 W2): `linkml:Any` is spelled in `schema_structure.py` (D-18) and
  `extensions/pydantic_split.py`; the generator imports the library's constant.
Lead-fixed: the checker's finding and L2 W2 (map rows for "from a UML class tagged value" and "a
derived slot that is no slot of the class"); L2 S5 (the Tests table: T6 and T7's generation
scenarios run in `tests/generator/feature/test_write_forms_generation.py`, D-21).
Under the floor, one line each:
- L3 W2 the start refusal sits in `kit.py`, not in `WriteTransformers`: D-8 decided its place.
- L3 S3 = L4+L5 S5 `ToolkitTypescriptGenerator.source_folder` is set by `_generator` after
  construction: `_generator` is the only construction path today; follow-up.
- L3 S4 `jsonschema` imported by no package module: `make check-architecture` (in
  `check-quality`) holds it.
- L4+L5 S4 `"with"` and `["label"]` repeated in `openapi.py` (stage 1): follow-up.
- L4+L5 S6 `derived_slots` called per slot in `components.py`: negligible, generation time only.
- L4+L5 S7 `written` a list used for `in`: negligible.
- L2 S4 the start refusal proven in the unit (T9) and feature tiers: the PLAN asked for both
  (T9, T11), on different stacks (a direct start, the served scenario).
- L1 and L3 note the stage 1 range `8bd14ed26..ad7e69a52` caught develop's `jsonld.py` (#666);
  the stage 1 review used the merge base. No finding.

### D-24

**The last rebase** (lead, 2026-12-02). After the post-fix `make check-all` (green at `09f53d35b`:
10579 unit and feature, 2616 generator passed; `make check-types` green), `develop` moved to
`35ce781f4` (#674 tenant-prefix-registry, #676 review-floor-sweep, #678 the converter's
`python_package`, which touch the model, the generator's model and the toy). As D-16, the rebase
took `develop`'s side of the conflicted files (`git rebase -X ours`, P-0003); every hand-written
change was then compared with the pre-rebase head file by file: only `CHANGELOG.md` (26 lines) and
`tests/audit/scenario-map.csv` (23 rows) had lost the stage's lines, and the lead restored them.
`make generate` and every refresh target changed only manifests; `make typecheck-ts`,
`make typecheck-openapi-ts` and `make check-map` green. The full gates ran once more on the rebased
head before the PR.
