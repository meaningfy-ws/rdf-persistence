# Design: uml-converter-followups

> Derives from: EPIC `uml-converter-followups` ([proposal.md](proposal.md#key-decisions), DEC-1
> to DEC-10); issue #590. Code at `f3f2819b3`; items `I-n` and lines in
> [`inputs/qa.md#triage`](inputs/qa.md#triage). Paths below are relative to
> `rdf_persistence_generation/uml/`.

## Context

The restructure's proof stands: 16 characterisation goldens
(`tests/generator/fixtures/uml/characterisation/*.txt`, two of them the reader's),
`test_uml_golden.py`, S7 (no pass writes `Context`) and the `uml-passes-are-pure` contract. Every
generator module is an input of the 28 `rp-manifest.json` files. Three AST guards glob `uml/*.py`
only. 35 test files import `uml`; none imports a private name.

## Goals / Non-Goals

**Goals:** DEC-1's 18 items, DEC-7's threshold met by every module, DEC-8's layers enforced, with
[S1 to S6](#test-design) green at every stage close. **Non-Goals:**
[proposal.md#no-gos](proposal.md#no-gos).

## Decisions

- <a id="pd-1"></a>**PD-1 Proof.** No golden is refreshed. A task is done when S1 and its own test
  pass, `make check-architecture` is green and `make check-generated` changes only the manifests'
  `inputs` entries (paths and `sha256`).
- <a id="pd-2"></a>**PD-2 Stage-1 edits** (bodies otherwise unchanged):

  | Item | Edit |
  |---|---|
  | I-6 | `PATH_SEPARATOR: Final = "/"` moves to `packages.py`; `packages.leaf_of(path: str) -> str` returns `path.rsplit(PATH_SEPARATOR, 1)[-1]`; `qea.py:389`, `convert.py:290` call it |
  | I-7 | `ea_terms.py` defines `NOT_MARKED`, `SHARED_MARK`, `COMPOSITE_MARK` (0, 1, 2), one per line; `qea.py:140` and `shapes.COMPOSITE` go; `links.py` compares with `COMPOSITE_MARK` |
  | I-8 | `SHAPE_FIELDS` names `MINIMUM`, `MAXIMUM`; `MANY: Final` |
  | I-9, I-10 | `Layout` no longer stores `self.elements`; `_slot_names(usages)` |
  | I-11 | both docstrings say "every enumeration" |
  | I-12 | `_ancestors`, `_descendants`, `_applicable` hold `tuple[...]`; the accessors return them, default `()` |
  | I-13 | `Built.notes` (`_module_notes(ctx)`, built in `convert`); `_write_module` reads it, five parameters, no `noqa` |
  | I-14 | `_check_slots(ctx, model, elements, aggregates, usages)` holds `convert.py:388-394`, returns `(usages, toolkit_usages)` |
  | I-21 | each cited id names its change, checked against the archived designs: "PD-19 of `aggregate-composition`" |
- <a id="pd-3"></a>**PD-3 `ctx.classified` (DEC-3).** `Context.__init__` sets
  `self.classified = Classified()` and drops the seven attributes; `_store_classified` becomes
  `ctx.classified = found`; each read `ctx.<attr>` becomes `ctx.classified.<attr>` (56 lines, 8
  modules, `test_uml_roles.py`). S7's chain walk stops at `ctx.classified`; S7 gains the case
  `ctx.classified.elements[k] = v` (one offence).
- <a id="pd-4"></a>**PD-4 Indexes (stage 7, DEC-4).** `lay_out` builds once, in usage order:
  `by_name: dict[str, list[Usage]]`, `used_in: dict[str, set[ModulePath]]` (from `by_name`) and
  `by_label` (a dict comprehension: last wins, as today). `choose_homes(used_in, reach)`,
  `shared_edges(by_name, used_in, homes, by_label)` (`min` over `by_name[name]`),
  `share(ctx, by_name, module_of, homes, lineage)`, `_references(elements, usages, parent_of,
  by_label)`; lineage's label to id derives from `by_label`. `_used_in` goes. `split_toolkit` calls
  `slot_by_uri` once per usage, appending to one of two lists in usage order.
- <a id="pd-5"></a>**PD-5 Guards and map (DEC-6, DEC-7).** The 11 rows of I-16 become
  `none,,,,none,design S3|S4|S5 (uml-converter-restructure)`; each new test gets a `none` row
  citing this design. S7, S9 and the purity test read `rglob("*.py")` below `uml/` and report a
  module by its path relative to `uml/`; S7's exemption names `convert.py` and `context.py` by that
  path. The size guard (S5) fails for a module over 300 lines unless the module is in
  `OVERSIZED`, which starts as the seven of [#module-map](#module-map) and loses each at its split.
- <a id="pd-6"></a>**PD-6 Layers (DEC-8, DEC-9).** Every `__init__.py` is empty but
  `adapters/qea/__init__.py`, which imports `read_qea` (DEC-10). Layer of each module: see
  [#module-map](#module-map). `.importlinter` gains `uml-layers` (`type = layers`, `containers =
  rdf_persistence_generation.uml`, layers `entrypoints`, `services`, `adapters`, `models`; since
  stage 8, `entrypoints`, `adapters`, `services`, `models`, by D-13);
  `uml-passes-are-pure` takes `source_modules = uml.services, uml.models` and forbids
  `uml.adapters.qea`, `uml.adapters.write`, `uml.entrypoints`. Until a module splits it stays at
  `uml/` top level and both contracts name it. The purity test's (a) becomes: the contract's
  sources are `uml.services` and `uml.models` plus the top-level modules still waiting. `pyproject`'s
  `rp-uml2linkml` points at `uml.entrypoints.cli:main`.
- <a id="pd-7"></a>**PD-7 Splits.** Each target below is one concern; a helper used by a sibling
  loses its underscore (DEC-9); the target modules' import edges point one way (arrow = imports).

  | Module | Target | Submodules (what moves in) | Edges |
  |---|---|---|---|
  | `qea.py` | `adapters/qea/` | `database` (`_open`, `_cannot_read`, `_check_schema`, `TABLE_COLUMNS`, `SQLITE_HEADER`); `rows` (`_text`, `_integer`, `_tag_text`, `_mark`, `_run_values`, `_run_state_rest`, `_of_types`, `_unexpected`, `_plain_boundaries`, `_no_rule`, the type constants `:114-148`); `subtree` (`_Reading`'s state: `__init__`, `_check_excluded`, `_load_objects`, `_select`, `label`) as `Subtree`; `package_rows`, `class_rows` (with `_tags`), `connector_rows` (with `_diamond_refusals`), `diagram_rows`, each `_Reading` method as a function of a `Subtree`; `state_machines` (`StateMachines`); `reading` (`read_qea`, and `read` calling the readers in today's order) | `reading` → the rest → `subtree` → `rows`, `database` |
  | `aggregates.py` | `services/aggregates/` | `findings` (`Findings`); `screening` (`Screened`, `Screening`, `is_own_graph`); `reach` (`Reach`, `walk`, `cycle_through`); `owned_ends` (`End`, `ends`, `accepted`, `link_ends`, `OwnedEnds`); `roots` (`RootComparison`); `pointers` (`Pointers`, `check_pointers`); `derivation` (`derive_aggregates`, `package_kinds`) | `derivation` → the rest → `findings` |
  | `classes.py` | `services/classes/` | `classification` (`collect_elements`, `_admit` to `_collect_outside`, the clash checks); `class_definitions` (`build_class`, `class_uri_of`, `_note_tags`, `_check_tenant_graph`, `root_path`, `check_root_paths`); `generalisations` (`parents`, `abstract_roots`, `_one_parent`, `_parent_label`, `_concrete_below`); `enumerations` (`build_enum`, `_permissible_value`, `_literal_meaning`) | `enumerations` → `class_definitions` |
  | `links.py` | `services/links/` | `link_slots` (`LinkSlots`, `link_usages`, `_marks`, `_name_of`, `_range_of`, `_enum_holder`, `_end_name`, `_end_bounds`, `_end_usage`, `_card_text`, `_ends`, `_check_pointers_found`); `refusals` (`_refusal`, `_composite_association`, `_refused`, `_dependency_target_ok`); `dependent_parts` (`dependent_parts`, `tree_parts`, `is_whole_end`, `is_part_end`, `_pointer_bounds`, `_record_pointer`, `_note_part_end`) | `link_slots` → the rest |
  | `conventions.py` | `services/conventions/` | `notes` (`missing_notes` and helpers); `drawings` (`_Drawing` to `_root_names`); `names` (the unprefixed lines); `lines` (`convention_lines`, the unused-enumeration, toolkit-parent and tenant-pointer lines); `_line` is dropped for `ReportLine(...)` | `lines` → `drawings`, `names` |
  | `workflows.py` | `services/workflows/` | `entries` (`workflow_entries`, `workflow_files`, `workflow_file_text`, `_built`, `_counts`, `_validated`, `_check_classes`); `placement` (`Drawn`, `_placed_once` to `_assigned`); `statechart` (`_workflow` to `_roles_of`) | `entries` → the rest; `statechart` → `placement` |
  | `convert.py` | `services/convert.py`, `services/schemas.py` | `convert` keeps the pipeline (`convert`, `_build`, `_adopt`, `_leave_inside`, the stores, `_check_slots`, `_usages`); `schemas` takes `Built` and what makes and writes the schemas (`_classes`, `_parts`, `_enums`, `_slot_names`, `_module_kinds`, `_module_notes`, `_write_module`, `_place`, `_imports`, `_toolkit_imports`, `_prefixes_of`, `_assemble`, `_root`, the four constants) | `convert` → `schemas` |
  | `toolkit_slots.py` | `services/toolkit_slots.py`, `services/member_roles.py` | `member_roles` takes `_member_roles`, `_is_collection`, `_is_member_candidate`, `_lone_self_roles`, `_lineage`, `_without_narrowed_parents`, `_fix_member_classes`, `_toolkit_names` | `toolkit_slots` → `member_roles` |
- <a id="pd-8"></a>**PD-8 GitNexus.** Before a stage's first move the lead runs `make reindex`
  and GitNexus impact on each module's public symbols; HIGH or CRITICAL goes to the owner with the
  reason (by moved-symbol count, as restructure D-6). `detect_changes` before the stage's last
  commit; a failed re-index is a D- (I-23).

## Module map

<a id="module-map"></a>Lines and statements (`ast.stmt`) at `f3f2819b3`.

| Module | Lines / stmts | Concerns | Layer, plan |
|---|---|---|---|
| `qea` | 946 / 488 | file and schema; row values; packages; classes; connectors; diagrams; tags; state machines | adapters, split ([PD-7](#pd-7)) |
| `aggregates` | 845 / 453 | screening; reach; owned ends; roots; pointers; findings | services, split |
| `convert` | 446 / 251 | the pipeline; schema assembly | services, split |
| `workflows` | 426 / 281 | placement; statechart rules; entries and files | services, split |
| `classes` | 418 / 232 | classification; class definitions; generalisations; enumerations | services, split |
| `conventions` | 411 / 177 | notes; drawings; names; model lines | services, split |
| `links` | 361 / 197 | link slots; refusals; dependent parts | services, split |
| `toolkit_slots` | 254 / 131 | toolkit slots; member roles | services, split |
| `shapes` 218/97, `cli` 205/110, `context` 203/105, `write` 201/94, `roles` 183/115, `tags` 174/118, `shared_slots` 166/97, `layout` 122/73, `naming` 122/64, `mixins` 110/66, `toolkit` 107/72, `packages` 96/43, `multiplicity` 87/54, `xsd_types` 79/32, `slots` 56/32, `modules` 43/29, `connectors` 30/15, `dump` 27/11, `ea_terms` 22/13, `definitions` 18/11 | | one each | move unchanged: models `ea_terms`, `naming`, `definitions`, `connectors`, `packages`, `modules`, `dump` (they import no `Context`); adapters `write`, `toolkit`; entrypoints `cli`; services the other ten |

## Algorithm / approach

**Example 1, indexes (PD-4).** Usages `title@Book`, `title@Shelf`, `size@Shelf` in modules `a`,
`b`; `_settle` loops twice. Today `_used_in` runs four times, `shared_edges` scans all usages for
`title` on each loop, `share` groups again, `_references` reads them: 8 passes. After: one
grouping and `_references`: 2. In general, `k` loops and `S` shared names: `2k + kS + 2` passes and
three label indexes become two passes and one.

**Example 2, the reader split (PD-7).** Today `_Reading.read` (`qea.py:413-437`) records the
unexpected rows, calls `_read_connectors`, `_outside_rows`, `_StateMachines(self).read()`, then
builds `UmlModel` from `_packages`, `_outside_packages`, `_classes`, `_class_record`, `_tags`,
`_boundaries`, `_diagrams`, `_objects`, and sorts the problems. After: `reading.read(subtree)` makes
the same calls, in the same order, as `connector_rows.read_connectors(subtree)`,
`package_rows.outside_rows(subtree, …)`, `state_machines.StateMachines(subtree).read()`, … on one
`Subtree` that holds the rows, the links, the compositions and the problems; the sort stays in
`read`. `reader_nested` and `reader_excluded` stay identical.

**Example 3, a stage's size guard.** Stage 4 starts by deleting `aggregates.py` from `OVERSIZED`:
S5 fails (845 > 300). After the split S5 passes: the largest submodule, `screening.py`, is about
230 lines.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Move a module into a sub-package before S7, S9 and purity read sub-packages | stage 1's recursive guards first | a guard that cannot see a file passes on it |
| Import `_name` from a sibling submodule | drop the underscore in its new home (DEC-9) | a private name across modules hides a dependency |
| Re-export moved names from `__init__.py` or the old path | update every importer, tests included | one path per name (DEC-9); a shim keeps two homes |
| Leave two new submodules importing each other | move the shared piece to the one the other imports (PD-7's Edges) | a cycle fails at import |
| Build `by_label` with `setdefault` | a dict comprehension | today the last element of a label wins |
| Change the reader's call order while splitting | one `reading.read` calling them as today | problems and records keep their order |
| Split a concern into one-helper modules | one concern per module (DEC-7) | `AP-OVER-FRAGMENTATION` |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| An output byte changes | S1 | the task stops and reports to the lead | revert that edit, record a D- |
| An index changes an order or a match | S1, `test_uml_aggregates*.py` | rebuild as the anti-patterns say | drop that index, record a D- |
| A layer imports upward or a pass imports the reader | `make check-architecture` (`uml-layers`, `uml-passes-are-pure`) | move the piece to its layer | the owner |
| A module is still over 300 lines after its split | S5 | split along the next concern | the owner, as a D- |
| GitNexus rates a move HIGH or CRITICAL | PD-8 | the owner decides before the move | none |
| A diff under `**/generated/**` beyond the manifests' inputs | `make check-generated` | stop | revert |
| A rebase conflict in a manifest | `git rebase` | take `develop`'s file, run `make generate`, commit | none: never merge hashes by hand |
| A changed function drops to Xenon rank B | `make clean-code` | statements to a private helper beside it (restructure D-5) | the owner |

## Risks / Trade-offs

- <a id="risk-1"></a>**RISK-1** (high, low) another change regenerates the manifests during seven
  stages: [tasks.md](tasks.md#parallel-work) rebase rule.
- <a id="risk-2"></a>**RISK-2** (medium, medium) another change edits `uml/` between stages: each
  stage starts on a fresh `develop` and checks `git log` on `rdf_persistence_generation/uml/`.
- <a id="risk-3"></a>**RISK-3** (medium, low) a consumer imports `uml.qea.read_qea`: the changelog
  entry and the how-to (DEC-10).
- <a id="risk-4"></a>**RISK-4** (low, low) a builder's `make generate` in a shared worktree stops
  other pytest sessions: own worktree per task.

## Test design

| Id | Proves | Where (lane `make test-generator`) |
|---|---|---|
| S1 | output unchanged: 16 characterisation goldens, the golden schemas | `test_uml_characterisation.py`, `test_uml_qea_characterisation.py`, `test_uml_golden.py` |
| S2 | `leaf_of`: `"a/b/c"` gives `"c"`, `"c"` gives `"c"`, `""` gives `""` | `test_uml_packages.py::test_leaf_of` |
| S3 | every parameter annotated `Context` below `uml/` is named `ctx`; `def f(c: Context)` is flagged | `test_uml_context_writes.py::test_every_context_parameter_is_named_ctx` |
| S4 | S9 names the three marks and reads tuple targets | `test_uml_ea_terms.py` |
| S5 | every module below `uml/` is at most 300 lines, but those in `OVERSIZED` | `test_uml_module_size.py` (new) |
| S6 | S7, S9 and the purity test see every module below `uml/`: each guard's file collector, given a `tmp_path` tree with `pkg/sub/x.py`, returns `sub/x.py` | the three files, one case each |

No test file moves; 35 change their imports; the purity test's (a) changes as PD-6 says, same lane.

## Delivery decisions

- <a id="d-1"></a>**D-1 Task gate (lead, 2026-12-01).** Rule P-0049 overrides `AGENTS.md`'s
  `make test-changed check-quality` and tasks.md's *Verification*: a builder runs the test files it
  edits or adds (red, then green), the S1 files when it touches generator code, and
  `make lint check-quality` once. No builder runs `make test-changed`, so no stage runs
  `make test-seed` (P-0022).
- <a id="d-2"></a>**D-2 Review set (lead).** Rule P-0005 overrides the LARGE set of `epic-delivery`:
  each stage gets one L2+L3 pass and the checker; the full review (L1, L2, L3 single, L4+L5 one)
  runs once, on stage 7. Tester: no (no invariant row; S1 and the guards are the property).
- <a id="d-3"></a>**D-3 Branches (lead).** As the owner's delivery prompt names them:
  `feat/uml-converter-followups` (stage 1) and `feat/uml-converter-followups-stage-<n>`, not
  tasks.md's `refactor/...`. A task that edits the generator works in
  `.worktrees/uml-converter-followups-<task>` on a branch from the stage branch; the lead
  fast-forwards the stage branch to it.
- <a id="d-4"></a>**D-4 GitNexus gate (owner, 2026-12-01).** `Context` rated HIGH (17 direct
  importers, all in `uml/` and its tests): the owner approved task 1.4. For stages 2 to 6 a HIGH or
  CRITICAL rating is pre-approved when every importer is inside `uml/` or the tests; an importer
  outside them goes to the owner. Each PR body records its ratings.
- **Stage 1 review (L2+L3, 7 findings).** Accepted: S1-R1 (Critical, the generator lane's result
  missing from the gate report): answered by the lead's `make test-generator` run, recorded in the
  PR body, no code change. The PD-2 I-21 example below (row I-21) corrected by the lead: the PD-19
  `convert` cites is `aggregate-composition`'s. Under the floor: S1-R3 the S5 rule test has no
  sub-package or allow-list case (the guard uses `rglob` and is exercised on the real tree from
  stage 2); S1-R4 the S7 `ctx.classified` case was green before PD-3 (kept as a pin); S1-R5 S3
  matches only plain `Context` annotations; S1-R6 `classes.py` "PD-9, PD-30 of `uml-to-linkml`"
  wording; S1-R7 a frozen count in `test_uml_context_writes.py`'s docstring.
- <a id="d-5"></a>**D-5 Stage 2's 21 modules (lead).** The module map's last row names 20; the 21st
  is `toolkit_slots`, which moves to `services/` now since tasks 6.4 and 7.1 find it there. D-4's
  condition checked by `git grep` before the brief: no code outside `uml/` and `tests/` imports
  `uml`; GitNexus impact on the re-index confirms it before the stage commit.
- <a id="d-6"></a>**D-6 Layer order (lead, for the owner's validation).** PD-6's order
  (entrypoints > services > adapters > models) lets a service import an adapter
  (`services/context.py` and `convert.py` import `adapters.toolkit`); `AGENTS.md` principle 1
  (`adapters → services`) reads the other way. PD-6 stands as the owner accepted it with DEC-8;
  principle 1 is written for `rdf_persistence/`. Shown to the owner at the end of the change.
- **Stage 2 review (L2+L3, 8 findings).** Accepted: S2-R2 re-labelled Critical (PD-6 says both
  contracts name a waiting module; `uml-layers` named none, so `qea` could import a service
  unchecked): lead-fixed, `uml-layers` puts the waiting passes beside `services` (`:`) and `qea`
  beside `adapters` (`|`); `make check-architecture` and the purity test re-run green (P-0049, a
  config line). Under the floor: S2-R1 the layer order (D-6); S2-R3 four map rows cite S5 for the
  purity tests; S2-R4 201 map rows name pre-move paths in the "covered code" note; S2-S1 the
  layer test compares whole sub-package paths (stage 3 adjusts it); S2-S2 services use the
  concrete `Toolkit`; S2-S3 no test pins the `layers` list; S2-S4 the purity test's docstring ids.
- <a id="d-7"></a>**D-7 The reader's unplaced pieces (lead).** PD-7 did not place `objects` and
  `boundaries`: `objects` joins `class_rows`, `boundaries` joins `diagram_rows`, the readers that
  use them. Helpers split for Xenon's module rank stay private beside their caller (restructure
  D-5); `_resolve_package` lost a clause that could never match (reviewed: equivalent).
- **Stage 3 review (L2+L3, 6 findings, none Critical).** Under the floor: S3-W1 no contract holds
  PD-7's edges inside `adapters/qea`; S3-S1 about 95 map rows name `uml/qea.py` as covered code
  (with S2-R4); S3-S2 the layer test lists every sub-package by hand; S3-S3 `reading.py` imports
  its siblings through the package; S3-S4 `objects` and `boundaries` (recorded as D-7); S3-S5 two
  stale `.importlinter` comments. Cold reader of `howto/uml-to-linkml.adoc` (3 findings, the
  path right): the page names `read_qea` but not its `package` and `excluded` arguments nor that
  it returns the problems as a list; older than this change, under the floor, for the follow-up.
- <a id="d-10"></a>**D-10 The aggregate pass's names and edges (lead).** A name only its own
  module uses keeps its underscore (DEC-9), against PD-7's list: `_End`, `_accepted`,
  `_link_ends` (`owned_ends`), `_Pointers` (`pointers`). `Screened` lost its underscore, so its
  frozen-class `AttributeError` reads "Screened is frozen"; nothing catches or reports it. The
  edges: `derivation` → `roots` → `reach` → `screening` → `findings`; `owned_ends` → `screening`;
  `pointers` stands alone. D-8 (stage 5) and D-9 (stage 6) number the later splits' choices.
- <a id="d-8"></a>**D-8 Shared helpers go to a leaf (lead, stage 5).** PD-7 puts `_name_of` in
  `link_slots`, but `refusals` and `dependent_parts` call it too, and `link_slots` imports both: a
  cycle. `name_of` lives in `dependent_parts`; `refusals` imports it from there. A builder's
  one-helper `end_names.py` was refused (`AP-OVER-FRAGMENTATION`). The rule holds for the later
  splits: a helper two siblings share goes into the leaf one of them already imports.
- <a id="d-9"></a>**D-9 `_validated` sits in `statechart` (lead, stage 6).** PD-7 lists it under
  `entries`, but `statechart`'s `_workflow` calls it while `entries` imports `statechart`: by D-8
  it moves to its caller.
- **Stage 5 review (L2+L3, 5 findings, none Critical).** Accepted: S5-W1 (the full gates still
  running at review) answered by the PR's gate report. Under the floor: S5-S1 `services/tags.py`'s
  docstring names `classes.build_class`; S5-S2 PD-7 lists six names private that DEC-9 made public
  (`note_tags`, `refused`, `dependency_target_ok`, `pointer_bounds`, `record_pointer`,
  `note_part_end`); S5-S3 no contract holds the edges inside `classes/` and `links/` (with S3-W1);
  S5-S4 seven map rows name `uml/links.py` or `uml/classes.py` as covered code (with S2-R4).
- <a id="d-11"></a>**D-11 Stage 6's departures from PD-7 (lead).** `conventions/lines` also
  imports `notes` (for `NO_NOTE`, with `CONVENTION_KINDS` in `lines`); `schemas` names
  `build_enums` and `build_classes` (from `_enums`, `_classes`) since a bare `classes` collides
  with a local of `convert()`; `toolkit_slots`' Xenon helper `_check_narrows` stays private in
  `member_roles`. `WAITING_PASSES` left the purity test with the last waiting pass.
- **Stage 6 review (L2+L3, 6 findings, none Critical).** Accepted: S6-W2 recorded as D-11; S6-W3
  (the full gates still running at review) answered by the PR's gate report. Under the floor:
  S6-W1 `test_uml_pass_signatures.py` skips, not fails, when a listed pass is missing (older than
  this change; for the follow-up); S6-S1 `statechart.py` keeps the old module docstring; S6-S2
  `drawings.py` names passes `PASSES` does not list; S6-S3 map rows name the old paths (S2-R4).
- <a id="d-12"></a>**D-12 DEC-4 met by reading (lead).** "The passes are counted" is checked by
  reading `lay_out` (one `by_name`, one `used_in`, one `by_label`) and `split_toolkit` (one
  `slot_by_uri` per usage), as 7.1's acceptance says; no test counts calls. The goldens hold the
  order and the first match; a call-counting test is left to the follow-up.
- **Full review of the epic (P-0005; L1, L2, L3 single, L4+L5 one; 20 findings, none Critical).**
  - L1 (0): stage 7's `min`, `by_label`, `used_in`, `split_toolkit` and the earlier logic edits
    are equivalent.
  - L2 (9). Accepted (8): L2-W1 as D-12; L2-W2 "seven modules" (eight split) and L2-S1 to L2-S6
    (sub-package count, "moved unchanged", DEC-9's exceptions, "no behaviour change", D-6 not in
    the proposal, 35 test files) reconciled in proposal.md (*What Changes*, *Impact*, P-0004).
    Under the floor (1): L2-S7 test design lists S1 to S6 (S7, S9 are the restructure's).
  - L3 (3). Accepted (1): L3-W2 services import the concrete `adapters.toolkit.Toolkit`, by the
    owner's answer to D-6 (D-13, stage 8). Under the floor (2): L3-W1 `models/dump.py` imports
    `yaml` in the innermost layer; L3-S1 flat slot modules in `services/`.
  - L4+L5 (8), all under the floor: L45-W1 two public `Findings` in `services`; L45-W2 two "first
    usage" orders in `shared_slots`; L45-W3 154 raw QEA column names; L45-S1 `shared_edges`' `min`
    per `_settle` loop; L45-S2 the package-path index built four times; L45-S3 `lineage` as a
    tuple; L45-S4 toolkit slots looked up up to four times; L45-S5 the packaging test checks one
    console script. The changelog entry for the reader stays under *Changed*, as DEC-10 chose.
- <a id="d-13"></a>**D-13 The layer order follows principle 1 (owner, 2026-12-01).** Asked about
  D-6, the owner chose to reorder now, as an extra small stage 8: a port (a `Protocol` of the
  toolkit lookups the services use) in `services/`, `adapters/toolkit.Toolkit` its implementation,
  imported only by `entrypoints/cli.py` (and the tests), and `uml-layers` reordered to
  entrypoints > adapters > services > models. Behaviour unchanged. The owner also chose two
  follow-up issues (7.2): the converter's floor items; the size and layer rules for the rest of
  the generator and the library. `entrypoints/cli.py` is the converter's composition root: it alone
  imports the adapters (`qea`, `write`, `toolkit`), which principle 1 leaves to the composition
  root; the `layers` contract allows that edge.
- **Stage 8 review (L2+L3, 7 findings, none Critical).** Accepted: S8-W1 (PD-6's order points to
  D-13) and S8-W2 (`cli` as the composition root, in D-13), lead-fixed in this file; S8-W3 (the
  full gates running at review) answered by the PR's gate report. Under the floor: S8-S1 the port
  shares `services/context.py` with the run's state; S8-S2 `class_annotations` is a writable
  attribute of the port; S8-S3 task 8.1 names a layer expectation the purity test does not hold;
  S8-S4 cosmic-python puts interfaces in `adapters/`, the repository's principle 1 in `services/`
  (a skillery-feedback item).
- **Stage 4 review (L2+L3, 6 findings, none Critical).** Accepted: S4-W1 and S4-W2 recorded as
  D-10; S4-W4 (the full gates still running at review) answered by the PR's gate report. Under
  the floor: S4-W3 no contract holds the edges inside `services/aggregates` (with S3-W1);
  S4-S1 `ends()` returns the private `_End`; S4-S2 `is_own_graph` could live in `models/`.

## Open Questions

None. DEC-1 to DEC-10 and the LARGE appetite were accepted by the owner on 2026-12-01
([`inputs/qa.md`](inputs/qa.md#the-owners-answers-to-round-2-2026-12-01-through-the-coordinator)).
