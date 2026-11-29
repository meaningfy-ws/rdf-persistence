# Design: session-and-converter-structure

> Derives from: EPIC `session-and-converter-structure` ([proposal.md](proposal.md), DEC-1 to
> DEC-11); issues #453, #343 (in part).

## Context

Code at `develop` 8d3a0b1a, as `inputs/qa.md` "What the code check found" lists it. Delivery
starts after three other EPICs merge (DEC-9), so line numbers here are indicative; symbols are
the reference. Layers are unchanged: `cascade.py` is a `persistence/services` module beside
`session.py`; `ea_terms.py` is a converter module that imports only generated enums.

## Goals / Non-Goals

**Goals:** every characterisation test (S1, S6) and every existing test green after each move;
the items of DEC-1 done; S2 to S5 and S7 to S9 hold.

**Non-Goals:** the EPIC's no-gos.

## Decisions

- <a id="pd-1"></a>**PD-1 `Cascade` (DEC-2).** In `cascade.py`:
  `Cascade(links, max_roots, registry, may_read, *, graph_of, query, asked)`, where `graph_of` is
  `Session._graph`, `query(text) -> list[ResultRow]` wraps `store.query(database, …)` and keeps
  `ResultRow`s, and `asked` is `Session._asked`. `Transaction.__init__` builds it. It owns the four
  dicts `parts`, `wholes`, `unlated`, `cascaded` (renamed without the underscore inside the class,
  private to it) and these methods, each the body of today's `Transaction` method named:

  | `Cascade` method | Today | Transaction-side input |
  |---|---|---|
  | `note_part(iri, triples) -> DependenceLink \| None` | `_note_part` | — |
  | `whole_of(part) -> str` | `self._parts[iri][0]` in `_keep_pointer` | — |
  | `expand(roots, held, remove_read)` | `_cascade` + `_discover` | `held(part) -> bool`: its graph has a change; `remove_read` = `Transaction._remove_read` |
  | `refuse_parts_of_removed(removed)` | `_refuse_parts_of_removed` | `removed`: root IRIs removed now |
  | `named(root)`, `veil_in_use(error)` | same names | — |
  | `check_wholes(removed, collected, first) -> list[SparqlTerm]` | `_check_wholes`, `_judge_collected`, `_guard_whole` | `first` = `len(self._guards)`; guard *i* gets index `first + i`, as today |
  | `note_unlated(removed)`, `late_part_guards(removed_graphs)` | same names | — |
  | `whole_graphs()`, `cascaded_whole(root)` | reads of `_wholes`, `_cascaded` in `_versions_found`, `_reasons` | — |
  | `refuse_gone_wholes(found)`, `refuse_late_parts(removed_graphs)` | same names, PD-2 | — |

  `_veiled` becomes a module function `veiled(error, whole)`. `_send_and_confirm` keeps its step
  order exactly; `_remove_read`, `_collect_removal`, `_refuse_links_to_removed`,
  `_refuse_dependents_of_removed` and `_still_referenced` stay in `Transaction`. The span
  `rp.session.cascade` wraps both `expand` and `refuse_parts_of_removed`, as it wraps `_cascade`
  today (whose last step is `_refuse_parts_of_removed`), so a `Conflict` from it still marks that
  span (`test_session_dependent_cascade.py`, the span test).
- <a id="pd-2"></a>**PD-2 One query each (DEC-3).** In `dependence.py`, two pure builders:
  `late_part_roots_query(roots, removed, links, registry)`, a plain join (no `FILTER EXISTS`, and
  no inner `VALUES ?lroot$n`: `_NO_LATE_PART`'s line binding the roots is dropped, so no outer
  variable is substituted into an inner `VALUES`, a corner where stores differ):
  `SELECT DISTINCT ?root WHERE { VALUES ?root { $roots } VALUES (?lt ?lp) { $links } GRAPH ?lg {
  ?lpart ?lp ?root ; a ?lt } GRAPH $registry { ?lg $p_kind $aggregate ; $p_owned_by ?lpart }
  FILTER (?lg NOT IN ($removed)) }`, and `holding_wholes_query(pairs)`, where `pairs` is
  `(whole graph, whole, link)`: `SELECT DISTINCT ?whole WHERE { VALUES (?g ?whole ?t) { one row
  per whole and whole class } GRAPH ?g { ?g rp:version ?v . ?whole a ?t } }`.
  `refuse_late_parts` raises the `Conflict` of today for the first root, in `sorted(unlated)` order,
  that the query returns. `refuse_gone_wholes` walks the wholes in today's order (by whole IRI);
  the first whose version is `None` raises at once, as today; the first time a whole needs the
  class check, the query runs once for all wholes and its answer is reused. `no_late_part_ask` and
  `whole_ask` stay (the whole check before the request still uses `whole_ask`).
- <a id="pd-3"></a>**PD-3 Rename (DEC-4).** `referrers.Dependents` → `DependentRecords`;
  keyword and attribute `dependents` → `dependent_records` in `Session.__init__`, `open_session`,
  `Tenancy.__init__`, `fake_session`, `remove_parts`, `referrer_links`, `referrer_guards`,
  `referrers_pattern` (the SPARQL placeholder `$dependents` keeps its name, so no request text
  changes, S1); `discussion.dependents` → `discussion.dependent_records`; `kit.py` passes
  `dependent_records=`. Every test passing `dependents=` is renamed in the same commit. CHANGELOG
  under `[Unreleased]` → `⚠ BREAKING`: "`dependents=` is now `dependent_records=` in `Session`,
  `open_session`, `Tenancy` and `fake_session`; rename the keyword." Docs:
  `architecture/index.adoc` (the collaboration row), `architecture/data-flows.adoc` (*Delete
  removes dependents*).
- <a id="pd-4"></a>**PD-4 One rule, one home (DEC-10).** In `schema_structure.py`:
  `concrete_class_names(view, name) -> list[str]` (today's generator `_concrete`, sorted names),
  `own_pointer(view, name) -> str | None`, `pointer_of(view, name) -> str | None` (first of the
  `is_a` chain, mixins out), `inherited_pointer(view, name) -> str | None`. `_concrete_iris`
  becomes `sorted(view.get_uri(view.get_class(n), expand=True) for n in concrete_class_names(…))`;
  `dependence_links`' ancestor test becomes `inherited_pointer(view, cls.name) is None`.
  `checks/dependence.py` deletes its four helpers and imports these. `whole_class_iris(links) ->
  frozenset[str]` is the union of `whole_classes`; `is_whole` is deleted. `ServiceKit.__init__`
  adds `self.dependence = tuple(dependence_links(view))` (today `kit.py` passes
  `dependence_links(view)` inline to `Tenancy`) and passes it to `Tenancy`, and adds
  `self.wholes = whole_class_iris(self.dependence)`, computed once; `AggregateOpenApi.__init__`
  takes `(view, cls, rp_path, *, cascades, wholes)` and `router.py` builds
  `AggregateOpenApi(kit.view, cls, rp_path, cascades=is_collection, wholes=kit.wholes)` per class;
  `openapi.py`'s `AggregateOpenApi.remove()` tests
  `view.get_uri(cls.name, expand=True) in self._wholes` (D-2).
- <a id="pd-5"></a>**PD-5 Split `_Pass` (DEC-6).** In `aggregates.py`, every method of `_Pass`
  lands in one class:

  | Class | Methods (today's names) |
  |---|---|
  | `_Findings` | `problems`, `lines`, `name`, `pair`, `problem`, `refuse`, `note` |
  | `_Screening` | `not_generated`, `is_own_graph`, `mark_inside`, `unmarked_parts_of`, `fill_inside`, `refuse_inside_generalisations`, `exempt`, `crossing`, `refused`, `bad_stereotype`, `bad_part`, `cross_kind`, `screen`, `is_dependent`; it ends in a frozen `_Screened(element, parent, inside, live, dependent)` |
  | `_Reach` (over `_Screened`) | `ancestors` and `part_ids` (computed once in `__init__`), `descendants`, `kind_of`, `is_part`, `applicable`, `derived_roots`, `tenant_root`, `tops`, `is_abstract_top`, `concrete_below`, `walk`, `successors`, `cycle_through`, `check_reach`, `wholes_of` |
  | `_OwnedEnds` | `choose`, `owned_ends` (it reads `is_own_graph` as `bool(each.own_graph)`, a module function shared with `_Screening`) |
  | `_RootComparison` (takes the `_Reach`) | `compare_drawn`, `drawn_roots`, `refuse_disagreeing`, `root_lines`; it calls `_Reach.wholes_of`, `kind_of`, `tenant_root` and `walk` |

  All share one `_Findings`. `derive_aggregates` runs them in `result()`'s order and builds
  `UmlAggregates` with the same two sorts. `check_reach`'s
  `else` branch reads `f"no root reaches it (wholes {self.wholes_of(key)})"`.
- <a id="pd-6"></a>**PD-6 `walk` and `cycle_through` (DEC-5).** Both become module functions of
  `aggregates.py` over a successor function, so a test can drive them with a plain graph:
  `walk(top, successors) -> list[int]` and `cycle_through(start, allowed, successors, key) ->
  list[int] | None`; `_Reach` passes its `successors` (today's, the `[part, *descendants(part)]`
  of each applicable composition, in order) and `key=self.name`. `walk`: a stack of iterators over
  the successors, starting with `top`'s iterator and `top` not in `seen` (as today, a cycle back to
  the top appends it); a class is appended to `seen` when first reached and its iterator pushed,
  so the order is the recursive preorder. `dead` is a local of each `cycle_through` call, reset on
  every call.
  `cycle_through`: the same depth-first search over `sorted(successors(node), key=key)`
  plus a set `dead` of classes fully explored without reaching `start`; a class in the path or in
  `dead` is skipped. Why the first cycle is the same: a class that failed with stack *P* and is
  reached again with stack *P′* before any success cannot succeed, because the path it would take
  passes a class *u* of *P* outside *P′*, and *u* would have found the rest of that path when it
  was explored. Both use explicit stacks, so no `RecursionError`.
- <a id="pd-7"></a>**PD-7 Dependence in the converter (DEC-6, DEC-8).** In `links.py`:
  `is_whole_end(end, pairs)`, `is_part_end(end, pairs)` (pure), and `_record_pointer(ctx,
  pointers, end, holder, slot)` (on a second pointer it records the problem and then overwrites
  the entry, last wins, as today). `link_usages` returns `LinkSlots(usages, pointers)` (a
  `NamedTuple`; `pointers: dict[int, str]`, the dependent root's id → its pointer slot);
  `_check_pointers_found` reads `pointers`. `convert._usages` returns them to `_build`, which
  returns them as a fifth value; `convert()` passes them to `_classes`, which passes `pointer=` to
  `classes.build_class` (today it reads `ctx.dependent_on`). `Context.dependent_on` is deleted.
  `WHOLE_END`, `PART_END` are deleted.
- <a id="pd-8"></a>**PD-8 Converter tidy (DEC-6, DEC-7).** `ea_terms.py` holds `DIRECTED`,
  `BIDIRECTIONAL`, `ARROW`, `NO_RULE_TAIL`, `MODULE_KIND`, `DOMAIN`, `CLASS_TYPE`,
  `ENUMERATION_TYPE`, `STATECHART_TYPE`; `qea.py`, `aggregates.py`, `links.py`, `conventions.py`,
  `classes.py`, `convert.py`, `context.py` import them and define none. `slots.UsageOrder(source,
  position, name)` is a `NamedTuple` (compares as today's tuple); `Usage.__init__` stores
  `UsageOrder(*order)`, so the callers that pass plain tuples (`slots.py`, `links.py` and the test
  helpers of `test_uml_conventions.py` and `test_uml_aggregates.py`) stay as they are;
  `conventions.py` reads `usage.order.source`. `qea._Reading.__init__` keeps `self.connector_rows =
  self._select("t_connector")`; the three readers use it.
- <a id="pd-9"></a>**PD-9 `_adopt` order (DEC-6).** A test in `test_uml_aggregates.py` style,
  through `uml_model.run`: classes X and Y with one `rp_path`, X a derived root, Y drawn «root» in a
  module of kind `technical` and left inside an «own graph» part → no `rp_path` problem; the same
  drawing without the own graph → the problem naming X and Y. It fails if `check_root_paths` runs
  before `_leave_inside`.
- <a id="pd-10"></a>**PD-10 Characterisation (DEC-11).** Stage 1:
  `tests/unit/persistence/test_session_cascade_requests.py` opens its sessions with a fixed clock
  (the commit marker's and the activity's times are in the update text; `fake_session`'s default
  is `utc_now`), records `store.sent("update")` and `store.sent("query")`, each in order, for the
  commits of S1's table, replaces each UUID by `<uuid-n>` in order of first appearance, and compares
  with `tests/unit/persistence/fixtures/cascade_requests/<case>.txt`, rewritten only when
  `RP_REFRESH_GOLDEN` is set. Stage 2: `tests/generator/unit/test_uml_characterisation.py` dumps
  `uml_model.run(drawing)` (problems, report, each schema as YAML) for the drawings of S6 into
  `tests/generator/fixtures/uml/characterisation/<drawing>.txt`, rewritten only by
  `RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/unit/test_uml_characterisation.py` (not
  `make refresh-golden`, which rewrites every `ext_`/`uml_` golden). Both are recorded on the rebased head before the stage's first move.

## Algorithm / approach

**Example 1, diagnosis (PD-2).** A transaction removes A1 and A2 (`unlated` = {A1: A1, A2: A2},
plus cascaded R1 → A1). Today: up to three `ASK`s, in order A1, A2, R1; the first `false`
raises. After: one `SELECT DISTINCT ?root` over {A1, A2, R1}; the answer {A2, R1}; the first in
`sorted(unlated)` order that is in the answer, A2, raises `Conflict("a part of A2 was added since
its parts were read; retry", iris=(A2,))`. For R1 the name is A1 (`unlated[R1]`), as today.

**Example 2, `cycle_through` (PD-6).** Allowed {B, C, D}, edges A→B, A→C, B→D, C→D, D→B. From A
by name: B, D, B (in path), no return → D dead, B dead; C, D (dead) skipped → `None`, as today,
with D explored once instead of twice.

**Example 3, batch rows (S3, S4).** `max_roots` 2; A1, A2 without results, A3 with R1, R2. A unit
of work removes A1, A2, A3 and commits in batches: [A1, A2] commits; [A3] cascades to 3 roots →
`CommitTooLarge` "…; 1 of 2 batches committed before it"; A3 stays pending.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Hand `Cascade` the `Session` or the `Transaction` | Plain values and callables (PD-1) | `session.py` would import `cascade.py` and back: a cycle |
| `ORDER BY ?root LIMIT 1` in the merged query | Choose the root in Python (PD-2) | Store IRI ordering is not today's `sorted` order on every store |
| Refresh a characterisation golden in the commit that moves code | Record before the move; a changed golden is a stop (PD-10) | The golden is the proof the move changed nothing |
| Cache `is_whole` on a `SchemaView` | Pass `whole_class_iris` from the kit (PD-4) | A view is mutable and hashed by identity |
| Cap `walk` or `cycle_through` at a depth | Iterate, with the `dead` set (PD-6) | A cap changes what a large model reports |
| Add an enum to `rp_generation.yaml` for the two dependence ends | Two predicates (PD-7) | A model change for a private discriminator |

## Error matrix

| Failure mode | Detected by | Response | Fallback |
|---|---|---|---|
| A move changes a request's text (guard order, guard index) | S1 goldens | the builder's task gate fails; the move is fixed, the golden untouched | revert the move |
| The merged late-part query names another root than today | S2 unit rows, IT-D4 on Fuseki | test fails | keep the per-root `ASK` (PD-2 dropped, lead records it) |
| A gone whole is found by version before the class check is needed | PD-2 order | `NotFound` with no query, as today | none |
| `walk`'s new order differs | S7 property test, S6 goldens | test fails | keep the recursive `walk`, no-go recorded |
| `cycle_through`'s new path differs | S7 property test | test fails | keep today's function, no-go recorded |
| A converter split reorders problems or lines | S6 goldens | test fails | fix the sort in `derive_aggregates` |
| A caller still passes `dependents=` | Python | `TypeError` at the call | CHANGELOG line names the new keyword |
| A request text depends on set or hash order (e.g. a `frozenset` of refusing classes), so an S1 golden differs between runs | 1.1 records each case under two `PYTHONHASHSEED` values | a differing case is reported to the lead; its golden compares the `VALUES` rows as a sorted list | none: the store result does not depend on that order |
| A whole check's guard index shifts because `first` is read before `expand` collects the cascaded removals | S1 (guard variables carry the index) | golden differs; the builder reads `first = len(self._guards)` after `expand` | none |
| An earlier EPIC added a guard or a batch path the plan does not name | rebase, S1 recorded after it | the builder brief names the new code | lead adapts PD-1's table |
| Unit of work in batch mode: a later batch's cascade is too large | S3 | `CommitTooLarge` "…; 1 of 2 batches committed before it"; earlier batch stays | the unit keeps the rest |
| Batch mode: a part written in a batch after its whole's batch removed the whole | S4 | `NotFound` naming the whole, "…; 1 of 2 batches committed before it" | none |

## Risks / Trade-offs

- <a id="risk-1"></a>**RISK-1** (high, medium): the three EPICs before this one change
  `_send_and_confirm`, the unit of work and the session tests; the rebase conflicts or the PLAN's
  table misses a new step. Mitigation: deliver last (DEC-9); start each stage on a fresh
  `develop`; record S1 and S6 on that head; the lead reconciles PD-1's table in the first brief.
  If the order must change, stage 2 (no shared file with the three) may go first; stage 1 waits.
- <a id="risk-2"></a>**RISK-2** (low, low): an in-process caller passes `dependents=`. Mitigation:
  BREAKING line (PD-3).
- <a id="risk-3"></a>**RISK-3** (low, medium): the merged queries behave differently on Fuseki.
  Mitigation: the lead runs `make test-containers` in stage 1; IT-D4 and IT-D5 cover both
  diagnoses.
- <a id="risk-4"></a>**RISK-4** (medium, low): the converter split changes an output order.
  Mitigation: S6 goldens.
- <a id="risk-5"></a>**RISK-5** (low, low): `checks/dependence._cycles` stays exponential on a
  crafted schema. Accepted: it must list every cycle, and a schema author controls the input.

## Test design

| Id | Proves | Where (lane) |
|---|---|---|
| S1 | Seven commits send the same requests: a whole with two levels and a loaded graph; a part add under a stored whole; a part replace; a late part (diagnosis); a gone whole (diagnosis); a veiled `InUse`; a remove with a dependent record | `tests/unit/persistence/test_session_cascade_requests.py` (`make test-unit`) |
| S2 | The diagnosis sends one query for any number of late-part roots and names the first in order; same for gone wholes; a gone-by-version whole sends none | `tests/unit/persistence/test_session_dependent_diagnosis.py` (unit) |
| S3, S4 | The batch rows | `tests/feature/dependent_aggregates.feature` + `test_dependent_aggregates.py` (`make test-feature`) |
| S5 | `whole_class_iris` and the four helpers: a positive and a negative case each; the OpenAPI golden unchanged | `tests/unit/schema/test_schema_structure_dependence.py`, the served golden (unit) |
| S6 | Six drawings convert identically: composition tree with abstract top; own graph not generated with inside classes; dependent part with pointer and part-end role; the refusal set (cycle, lost part, inside generalisation, cross kind, two pointers, no pointer, multiplicity); drawn roots disagreeing; associations of every direction | `tests/generator/unit/test_uml_characterisation.py` (`make test-generator`) |
| S7 | `walk` and `cycle_through` equal the oracle on random graphs of up to 8 classes; a 3000-class chain walks without `RecursionError` | `tests/generator/unit/test_uml_aggregates_walks.py` (generator) |
| S8 | PD-9 | `tests/generator/unit/test_uml_aggregates.py` (generator) |
| S9 | No module defines a constant of `ea_terms.py`; `conventions.py` and `classes.py` import nothing from `qea.py` | `tests/generator/unit/test_uml_ea_terms.py` (generator) |

**Tests moved or rewritten.** None moved. Rewritten only by the keyword rename (PD-3: the 15 test
files passing `dependents=` (D-3), same lanes, same assertions) and by moved imports in
`test_schema_structure_dependence.py` and `test_dependence_check.py` (unit and generator lanes,
same assertions). S1's two diagnosis goldens change once, in PD-2's commit (task 1.4), and only
there; S2 has no golden.

## Open Questions

None. Every question was decided for the owner (`inputs/qa.md`).

## Delivery decisions

PLAN fixes after the rebase on `develop` 9eed2ea1 (after #512, #520, #519), task 0.1, by the lead.
The bet holds; no re-shape.

- <a id="d-1"></a>**D-1 PD-1, the absence guards.** #520 (PD-12 there) added `_rely_on_absent` and
  `_absence_guards()`; `_send_and_confirm` now builds its guards as `[*self._guards, *key_guards,
  *referrer_guarded, *self._late_part_guards(), *self._absence_guards()]`. The absence guards stay
  in `Transaction` (they are no dependence code); `Cascade.late_part_guards` keeps its place before
  them, so the guard order and every request text are unchanged. Every other symbol of PD-1's table
  is where the table says.
- <a id="d-2"></a>**D-2 PD-4, the OpenAPI call site.** #520 made `AggregateOpenApi` take
  `cascades` keyword-only, and `is_whole` is called in `openapi.py` `AggregateOpenApi.remove()`,
  not in the router. `wholes` joins `cascades` as a keyword; PD-4 is rewritten so.
- <a id="d-3"></a>**D-3 PD-3, the test count.** 15 test files pass `dependents=`, not 14: #512 added
  `tests/unit/collaboration/test_assignee_release_service.py`. Task 1.5 renames all of them.
- <a id="d-4"></a>**D-4 S3, S4, where batch mode lives.** The batches are cut and counted in
  `persistence/services/mapper.py` ("… of … batches committed before it"); the task 1.2 brief
  names it. No production change in 1.2.
- <a id="d-5"></a>**D-5 The developer's grant (2026-11-29).** Commit, push, PR and merge into
  `develop` for this change once `make check-all` is green locally, without waiting for GitHub CI.
- <a id="d-6"></a>**D-6 The HIGH impact (developer, 2026-11-29).** GitNexus rates `Session` and
  `Transaction` HIGH (22 to 23 direct importers, 51 to 52 symbols within three hops), `_Pass` LOW
  (2 direct). The HIGH is the classes' fan-in: stage 1 keeps every public signature but the
  BREAKING rename of PD-3. The developer chose to proceed as planned: characterisation first,
  `make check-all` and `make test-containers` before the PR, the default review set.
- <a id="d-7"></a>**D-7 Task 1.6 runs beside 1.3.** The roadmap puts 1.6 after 1.3, but they share
  no file (1.3: `session.py`, `cascade.py`; 1.6: `schema_structure.py`, the generator's
  `checks/dependence.py`, `api/entrypoints/{kit,openapi,router}.py`), and 1.6 edits a generator
  input, so it runs in its own worktree (`.worktrees/session-and-converter-structure-1.6`, from
  1d8e4463) with `make generate` there; the lead brings its commit onto the branch after 1.3.
- <a id="d-8"></a>**D-8 How 1.3 adapted PD-1.** `Cascade.check_wholes(removed, collected, first)`
  returns its guards and `Transaction` appends them (index `first + i`, `first` read after
  `expand`, as before); a whole refused partway no longer leaves the earlier guards in
  `_guards`, which no one reads since the commit raises. `Transaction._rows` wraps
  `store.query` and keeps the `ResultRow`s (PD-1's `query`). `whole_graphs()` returns a list;
  `_versions_found` keeps its insertion order. PD-1's `max_roots` parameter is `root_limit`:
  `max_roots` is on the package's removed-keyword list (`test_removed_keywords_adversarial.py`);
  `cascade` joins the persistence services' `created` row of `tests/unit/layout_table.py`
  (lead-fixed after the task gate). Under the floor: `test_cascade.py` was written
  after the module, so it was never seen red (the S1 goldens and the unedited session tests are
  the move's proof).
- <a id="d-9"></a>**D-9 The worktree's extras.** The change worktree's `.venv` was first created
  by a bare `uv run` without extras, so 1.3's task gate failed 240 generator, API and settings
  tests on imports. The lead ran `make install` (`uv sync --all-extras`), re-ran 1.3's gate and
  re-seeded. A builder's own worktree runs `make install` before its first test.
- <a id="d-10"></a>**D-10 Tasks 1.4 and 1.5 run side by side.** They share no file. 1.4 refreshes
  S1's two diagnosis goldens on purpose and 1.5 must leave every golden unchanged, so 1.5 runs in
  its own worktree (`.worktrees/session-and-converter-structure-1.5`, from a0dc4a03); the lead
  brings its commit onto the branch after 1.4 and runs S1 on the result.
- <a id="d-11"></a>**D-11 Which S1 goldens PD-2 changes.** The PLAN named `late_part` and
  `gone_whole`. In fact `late_part` and `veiled_in_use` change (the veiled `InUse` case runs the
  late-part diagnosis first: three per-root `ASK`s become one `SELECT DISTINCT ?root`, nothing
  else), and `gone_whole` does not (its whole is gone by version, so no query is sent, as PD-2
  says). The lead refreshed `veiled_in_use` in task 1.4's commit after reading its diff. Under
  the floor: the two builders' tests in `test_dependence.py` were written after the functions.
- <a id="d-12"></a>**D-12 Stage 1 review (one L2+L3 pass, P-0005).** No Critical finding, so no
  fix pass. Under the floor, carried to the end-of-epic full review (task 2.6):
  W1 `dependence.no_late_part_ask` has no caller since PD-2 (PD-2 kept it; only `whole_ask`'s
  reason holds); W2 `test_dependence.py:198` has no negative case for the `rp:version` condition
  of `holding_wholes_query`; S3 the builder test re-checks query text the S1 golden pins; S4 the
  gone-whole order "first by whole IRI" is not pinned with two wholes; S5 `dependence_links`
  reads `RP_DEPENDENT_ON` directly beside `own_pointer`; S6 `Cascade`'s three store callables
  could be one `Protocol`. Noted for L4: `pointer_of` names two different functions
  (`dependence` and `schema_structure`).
- <a id="d-13"></a>**D-13 Stage 2 branch and the red S7 tests.** Stage 2 runs on
  `feat/session-and-converter-structure-stage-2` from develop 7936ccff (#539 merged); nothing
  under `rdf_persistence_generation/uml/` changed since the PLAN's base, so PD-5 to PD-9 stand.
  Task 2.2's S7 tests compare the oracles with module functions that only 2.4 adds; so that every
  task gate between them stays green, they are committed `xfail(strict=True, reason="until 2.4")`
  and 2.4 removes the mark (a strict xfail that passes early fails).
- <a id="d-14"></a>**D-14 No `UsageOrder` (PD-8, DEC-7 in part).** The repository's model guard
  (`tests/unit/testkit/test_model_guard.py`, rule P-0007) refuses a hand-written `NamedTuple`, and
  a guard exemption would be a workaround. A LinkML class would turn a sort key into a generated
  model that does not compare as a tuple, risking the S6 order for a readability gain. So the
  usage order stays today's plain tuple and `conventions.py` reads it as today; the rest of PD-8
  (`ea_terms.py`, `connector_rows`) is delivered. Recorded in `proposal.md`'s reconciliation as
  not delivered, with this reason (P-0004). Under the floor: S9's test was written with the moves,
  not red first.
- <a id="d-15"></a>**D-15 Record shapes the model guard accepts.** For the same reason as D-14,
  PD-5's frozen `_Screened` and PD-7's `LinkSlots` are plain classes with `__slots__` and typed
  annotations (the shape of the existing `_End`), not `NamedTuple`s; `_Screened` refuses
  `__setattr__`. Under the floor: 2.4's task gate stopped on two mypy errors (a `key` typed
  `Callable[[int], object]`, `_Screened`'s unannotated slots); the builder fixed them and re-ran
  `check-quality`, and the lead re-ran its test lane (12271 passed).
- <a id="d-16"></a>**D-16 Task 2.5's adaptations.** `build_class` (with `pointer=`) and
  `links._end_usage` (with `pointers`) take six arguments and carry `# noqa: PLR0913` with their
  reason, as `aggregates.py` does: a parameter object would hide PD-7's explicit data flow.
  `_dependence_end`'s note on the part's end became `_note_part_end`. The acceptance grep for
  `dependent_on|WHOLE_END|PART_END` holds over `uml/`; elsewhere `dependent_on` is the
  `rp_dependent_on` annotation and the docs field `DocLink.dependent_on`, which PD-7 does not
  touch. Under the floor: the builder applied the `links.py` edit with a script run from Bash,
  against its brief; the lead read the diff (`_end_usage`'s branches are unchanged) and S6 holds.
- <a id="d-17"></a>**D-17 The end-of-epic full review (P-0005: L1, L2, L3 single, L4+L5 one).**
  No Critical finding in any lens (L1 0, L2 5, L3 10, L4+L5 16, with overlaps). The stage loop
  fixes only Critical findings, but the warnings below are defects this epic itself introduced in
  what it ships (an incomplete BREAKING note, docs and names the rename left half done, dead code
  and a name clash it created, a constant `ea_terms.py` was meant to own), so the lead accepts them
  for one fix pass, one fixer, `max_red_runs` 3:
  - **F-1** delete the uncalled `dependence.no_late_part_ask` (L2 W2, L3 W1, L5; D-12 W1).
  - **F-2** a negative case for `holding_wholes_query`'s `rp:version` condition (L2 W1; D-12 W2).
  - **F-3** `CHANGELOG.md` names every public break: `DependentRecords`,
    `discussion.dependent_records`, `is_whole` removed for `whole_class_iris`, `AggregateOpenApi`'s
    `wholes=` (L4).
  - **F-4** `architecture/data-flows.adoc` speaks of dependent records, not dependents (L4).
  - **F-5** finish the rename in private names: `_without_dependents`, `_DROP_DEPENDENTS`,
    `_refuse_dependents_of_removed` and the `referrers.py` docstring; no request text changes (L4).
  - **F-6** `dependence.pointer_of` becomes `pointed_whole`, ending the clash with
    `schema_structure.pointer_of` (L4; D-12).
  - **F-7** `dependence_links` calls `own_pointer` (L3 W3, L5; D-12 S5).
  - **F-8** the association-class `SubType` gets one home in `ea_terms.py`; each comparison keeps
    its own normalisation (L5).
  - **F-9** stale text: the walks test's module docstring, `dependence.py`'s "Transaction and
    Session own the calls", `ea_terms.py`'s docstring, `Cascade._max_roots` → `_root_limit` (L2,
    L3, L4).

  Under the floor (not this epic's, or a judgement call): the association direction rule's two
  homes in `aggregates.py` and `links.py` (L3 W2, older than this epic; it belongs to #343's "one
  owner" item); `descendants` recomputed per call, `set(lost)` rebuilt per loop pass, `queue.pop(0)`
  in `aggregates.py` (L5, older code); a `Protocol` for `Cascade`'s store callables and the
  documented call order (L3, D-12 S6); `_build`'s five-value tuple and `aggregates.py`'s size
  (L3, L5); `_Screened`'s hand-rolled freeze (L3; the model guard also refuses dataclasses, D-15);
  the names `pairs`, the `pointer` bool, the thrice-built removed set, `pointer_of`'s shared
  generator and the `Refusal` tuple (L4); the builder test that re-checks query text and the
  two-whole order of the gone-whole diagnosis (L2; D-12 S3, S4).
