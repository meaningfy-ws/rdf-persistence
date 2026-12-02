# Design: generation-across-targets

> Derives from: EPIC `generation-across-targets` (`proposal.md`; issues #648, #649, #651). DEC-1 to
> DEC-8 are cited, not restated. Planning decisions are D-n, each a heading.

## Context

At `b57109fbb`: `pydantic_split.py:289-305` imports a module naming `python_package` (PD-3); the
converter writes `module_kind` only; `_run_target` drops each view; `lock_step` refuses at an
unchanged version. Anchors: `evidence/attack.md`.

## Goals / Non-Goals

**Goals:** the three ADDED requirements (`specs/`), the scenarios of
`features/generation_across_targets.feature`, in three stages (DEC-1).
**Non-Goals:** the EPIC's No-gos; any edit to `hard.py`, `pydantic_split.py`, `steps.py`, `lock.py`.

## Decisions

### D-1

**The models** (`rp_generation.yaml`, the lead runs `make generate`), each added in the stage
that uses it: stage 1, `UmlSettings.python_package` (string, optional, "The Python package every
converted schema is generated into"); stage 2, `SchemaLock.reset_changes` (string, multivalued,
optional, "The refused changes a `--reset-lock` run accepted at this version, in words") and
`GenerationTarget.reseeds` (boolean, optional, TOML key `reseeds`, no `cli_flag` annotation, so
no flag sets it: "This target's deployments are re-seeded, never migrated; `--reset-lock` may
reset its lock"); stage 3, `HardRule.project_iri` ("One expanded IRI names one element across the
targets of a run").

### D-2

**The converter** (DEC-2). `load_settings` reads `content.get("python_package")`; a value that is
not a string, or any of whose `.`-separated parts fails `str.isidentifier()` (the test of
`pydantic_split.py:_dotted_package`, so both agree on every value), raises
`PrefixesFileError("<path>: python_package <v> is not a dotted Python name")` (exit 2).
`_write_module` and `_root` add the annotation `python_package` (`annotation("python_package",
value)`) when the setting is set, beside `module_kind` on modules. Nothing else changes.

### D-3

**The project check** (DEC-3, DEC-4), new module `rdf_persistence_generation/checks/project_iris.py`:

```python
Entry = tuple[str, str, str, str]   # (kind, file, name, range); kind: class|enum|slot|value
def iri_index(views: Sequence[SchemaView]) -> dict[str, set[Entry]]
def project_iri_problems(views: Sequence[SchemaView], base: Path) -> list[CheckProblem]
```

`iri_index` walks `view.schema_map` of every view; skips a schema whose `module_kind` is
`technical`, read as `checks/boundary.py:_kind_of` reads it (`annotation`, lower-cased); `file`
is `Path(schema.source_file).resolve()` as text (fallback `schema.id`), so a module in several
closures gives the same entries (a set). Classes: `class_uri` or `<default_prefix>:<name>`;
enums: `enum_uri` or the same default; slots and class attributes (not `identifier`) by
`slot_iri` (`schema.py:214`), range `slot.range or schema.default_range or "string"`, the
**defining** module's default: a property's meaning is its module's, and one entry per module
keeps the count-once rule (the generated type may take the root's `default_range`; RISK-7);
values: each permissible value's `meaning`. IRIs are expanded with the defining view; an IRI under
`https://w3id.org/linkml/` is skipped (D-6). An IRI is refused when, with `n` the classes and
enums on it: `n ≥ 2`; or `n ≥ 1` and a slot or value; or a slot and a value; or its slots have
two ranges. **The rule holds within one module, one target and a one-target run too** (two
classes on one `class_uri` in one target, which `hard.py` passes today, are refused: BREAKING,
E-18). One problem per IRI: `rule_problem(HardRule.PROJECT_IRI, iri, "names " + "; ".join(f"the
{kind} {name} of {where}") + ": give each its own IRI, or import one module from the other")`,
entries sorted; `where` is the file relative to `base` when it lies under it, else the module's
`id` (a toolkit module, E-20). `project_iri_problems(views, base)` takes `base` for that.

### D-4

**The pipeline** (DEC-4). `_run_target` returns `(problems, view | None)`; `generate` gains
`project_checks: Sequence[Callable[[Sequence[SchemaView], Path], list[CheckProblem]]] = ()` and
`reset_lock: bool = False`. After `_run_targets`, when no problem, it runs each project check on
the loaded views, each problem `replaced(step="project check")`; any problem stops the run before
`_publish_all`, in `--check` too. `cli._run` passes `(project_iri_problems,)` only when
`pipeline_steps` is not `None` (the check needs LinkML's views, as the steps).

### D-5

**The reset** (DEC-5 to DEC-7). `Run` gains `reset_lock: bool = False`, set by `generate`.
`cli`: `--reset-lock` (`store_true`, help "accept, at an unchanged version, the changes the lock
refuses, and record them in the lock"); with `--check` it prints `rp-generate: --reset-lock writes
the lock; it cannot run with --check` and returns `EXIT_USAGE`; when no target of the run has
both `migrations` and `reseeds`, it prints `rp-generate: --reset-lock needs reseeds = true on a
target with migrations` and returns `EXIT_USAGE`. A run resets **only** the targets that declare
`reseeds` (Q-10 (c)); every other target's lock is checked as without the flag (E-19).
`lock_step` (`resetting = run.reset_lock and run.target.reseeds`):

- `_refused(old, new) -> list[LockChange]`: the changes `_change_problems` refuses today (not
  migratable, or not in `NOT_STEPPED` at an unchanged version); `_change_problems` maps it.
- `lock_problems`, when `resetting` and the lock is readable and of the same schema id: a
  migration file in the folder (any `*.yaml` that `_existing_migrations` globs, loadable or not,
  committed or a fresh draft) → `--reset-lock: <folder> holds migrations, so this target keeps its
  data: remove reseeds or raise version: instead`; a changed version → `--reset-lock resets at an
  unchanged version; the version changed from <old> to <new>: run without it`; both are reported
  when both hold (E-21); with neither, the change problems are dropped. The chain-left and
  schema-id refusals stay; with no lock the run is a plain first run (E-15).
- `write_lock`: `kept = old.reset_changes` when old is a lock at the new version, else `[]`; with
  `run.reset_lock`, `accepted = [described(c) for c in _refused(old, new)]` and one line printed
  each, `rp-generate: --reset-lock: <schema file>: accepted at version <v>: <change>`;
  `new.reset_changes = list(dict.fromkeys(kept + accepted)) or None`; then staged as today.

### D-6

**Leave LinkML's namespace out**: `linkml:Any` is an idiom three toolkit modules repeat
(`probe_iris_toolkit.txt`), not a clash.

### D-7

**Order and rebase.** Each stage starts on a `develop` holding the one before. A generated file in
conflict: `develop`'s side, then `make generate`.

## Algorithm / approach

Worked examples, with the full output lines: [`inputs/worked-examples.md`](inputs/worked-examples.md).
In short: #648, a value target imports `Notice` from `app.domain.generated.app_records` and defines
none; #649, two value targets with `PlanItem` on `ex:PlanItem` give one `[project_iri]` line
naming both files, and importing one from the other passes; #651, a slot removed at "1" is
refused plainly, accepted and recorded with `--reset-lock` on a `reseeds` target, kept by the next
plain run, dropped at "2".

Idempotency: a reset rerun accepts nothing new and writes the same lock; the project check
writes nothing.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Edit `pydantic_split.py` for #648 | write the annotation in the converter | PD-3 already imports it |
| Add the IRI check as a target step | a project check in `generate` | a step sees one view |
| Count a shared module per target | key by resolved file and name | DEC-3: counted once |
| Compare `None` with `string` ranges | resolve `default_range` | false refusals (probe) |
| Read `--reset-lock` from `pyproject.toml` | a flag only | DEC-5 |
| Drop the record on a plain run | carry it at the same version | DEC-7 |
| Hand-merge a generated file | `make generate` | D-7 |

## Error matrix

| Failure mode | Detected by | Handling | Test |
|---|---|---|---|
| E-1 `python_package` not a dotted name | `load_settings` | exit 2, the key named | T1 |
| E-2 no key | `load_settings` | output as today | T1, T3 |
| E-3 key differs from the target's package | the import check after generation | exit 1, module named (Q-17) | T2 |
| E-4 one IRI on two classes in two targets | `project_iri_problems` | exit 1, nothing written | T4, T6 |
| E-5 a module shared by two targets | the set of entries | no problem | T4 |
| E-6 slot and value meaning on one IRI | the same | refused | T4 |
| E-7 two slots, one range, two names | the same | passes | T4 |
| E-8 a clash only in technical modules | `module_kind` | passes | T4 |
| E-9 a target fails to load | `_run_target` | its problem only; no project check | T5 |
| E-10 rename at "1", no flag | `lock_problems` | refused as today | T7 |
| E-11 `--reset-lock` with a migration file | `lock_problems` | exit 1, folder named | T7 |
| E-12 `--reset-lock` at a raised version | `lock_problems` | exit 1, both versions named | T7 |
| E-13 `--reset-lock --check` | `cli.main` | exit 2 | T8 |
| E-14 `--reset-lock` on an unreadable or foreign lock | `lock_problems` | refused as today | T7 |
| E-15 `--reset-lock`, nothing refused | `write_lock` | the plain run's lock | T7 |
| E-16 another target fails after a reset line printed | `generate` | exit 1, nothing written | T8 |
| E-17 a draft migration written, then the project check fails | `generate` | the draft stays (as today after a later target fails) | T5 |
| E-18 two classes on one IRI inside one target | `project_iri_problems` | refused (BREAKING) | T4 |
| E-19 two targets with `migrations`, one with `reseeds` | `lock_step` | only it resets; the other refuses as today | T7 |
| E-20 a clash naming a module outside `base` | `where` | named by its `id` | T4 |
| E-21 migration file and changed version both | `lock_problems` | both lines | T7 |
| E-22 `--reset-lock`, no target with `reseeds` | `cli.main` | exit 2 | T8 |

## Risks / Trade-offs

Provisional (planner, 2026-12-01); full text in [`inputs/risks.md`](inputs/risks.md).

| Id | Risk | Likelihood / impact | Response |
|---|---|---|---|
| RISK-1 | a parallel change edits these files | medium / a rebase | do: D-7, task 0.1 re-counts |
| RISK-2 | a project with a clash (across or inside a target) is refused | low / generation stops | do: CHANGELOG, the message's fix |
| RISK-3 | a `reseeds` target with kept data and no migration file resets | low / high | accept: key, flag, lines, record, how-to |
| RISK-4 | a toolkit fixture now clashes | low / a red test | do: `make check-all`, own IRI |
| RISK-5 | another value-target step fails on a converted module | low / a re-plan | do: task 1.3 runs every step |
| RISK-6 | an older library refuses `reset_changes` or `reseeds` | low / one regeneration | accept: CHANGELOG |
| RISK-7 | a shared module's missing range typed by each root's default | low / as #649 | accept: how-to advises a range |

## Tests

Tier unit unless named; each written first and seen red.

| Id | Proves | File |
|---|---|---|
| T1 | E-1, E-2; the annotation on every module and the root | `tests/generator/unit/test_uml_cli.py`, `test_uml_write.py` |
| T2 | the #648 repro end to end; E-3 | feature: `tests/generator/feature/test_generation_across_targets.py` |
| T3 | no key: the converter's goldens unchanged (run, not edited) | `tests/generator/unit/test_uml_golden.py` |
| T4 | the index and the rules: E-4 to E-8, E-18, E-20, D-6, counted once | `tests/generator/unit/test_project_iris.py` (new) |
| T5 | `generate` runs project checks after every target, before publishing, in `--check`; E-9 | `tests/generator/unit/test_generate_cli.py` |
| T6 | the #649 repro through `rp-generate` | feature, as T2 |
| T7 | E-10 to E-12, E-14, E-15, E-19, E-21; the record carried and dropped | `tests/generator/unit/test_lock_step.py` |
| T8 | E-13, E-16, E-22; the flag reaches the lock | `test_generate_cli.py`; feature, as T2 |

No test is moved or rewritten. Each new test gets its row in `tests/audit/scenario-map.csv`.

## Delivery decisions

Taken by the lead (R-0007), for the owner to validate at the end.

- **DD-1** Stage 1 is on branch `feat/converter-python-package` (the owner's name, not
  `feat/generation-across-targets-1` of task 0.1); stages 2 and 3 follow the same `feat/<topic>`
  form.
- **DD-2** The lead's session is confined to the stage worktree, so builder worktrees sit inside
  it, under its git-ignored `.worktrees/` (`gat-<task>`); pytest collects only `tests/` and ruff
  honours `.gitignore`, and the lead removes them before `make check-all`.
- **DD-3** Serena runs rooted at the main checkout and cannot be switched here, so builders read
  with Read and Grep and edit with Edit on absolute worktree paths (`develop/agents.adoc#serena-worktree`).
- **DD-4** The owner's sign-off (`evidence/signoff.md`) sits in PR #672, not yet merged; delivery
  goes on the owner's word of 2026-12-01, and each stage rebases on `develop` when #672 lands.
- **DD-5** The signed-off scenario "A value schema holds a class converted from UML" named the
  module `app.domain.generated.records`; the converter names a module `<root>_<package>`
  (`uml/models/modules.py:module_name`), so the module is `app.domain.generated.app_records`. The
  quoted value is corrected in the feature, the `rp-uml-import` delta and this design (found by
  task 1.3); the behaviour signed off is unchanged. `inputs/worked-examples.md` stays as written.
- **DD-6** Two facts the worked example leaves out, found by task 1.3: a value target that imports a
  converted module declares `module_kind: value` and its own `python_package`, and the converted
  target needs `migrations`, its root class being stored.
- **DD-7** Each stage is reviewed by one pass of lenses L2 and L3 together, and the full review
  (L1, L2, L3 apart; L4 with L5) runs once after stage 3 (rule P-0005, `develop/agents.adoc#challenge`).
- **DD-8** In a `project_iri` problem, an enum value is named `<Enum>.<key>` and a class attribute
  `<Class>.<attribute>` (D-3 says "name"); a class, an enum and a top-level slot by their own name.
- **DD-9** The signed-off steps quote the IRI as `"ex:item"`; the check prints it expanded
  (`http://example.org/item`), so the step expands the CURIE before it compares. The scenario text
  stays as signed.
- **DD-10** E-17 (a draft migration stays when the project check then fails) gets no test: a draft
  is written straight into the migrations folder, as when a later target fails today, so the test
  would restate `generate`. E-16 is proven by the stage 2 scenario "Only the target that declares
  re-seeding is reset" (a reset line printed, the other target refused, nothing written).
- RISK-4 did not occur: with the check wired in, the toolkit's 25 targets and the toy's 3 generate
  with no `project_iri` problem.

### Full review after stage 3 (L1, L2, L3; L4+L5): the fix pass and the floor

The fix pass (one fixer, one pass) takes the one Critical and, by the lead's choice (R-0007), the
small items earlier stages sent to the end of the epic plus three Warnings that each cost a few
lines:

- **C3-1** (L2 W1, raised to Critical: RISK-2, RISK-4) The spec leaves `identifier: true` slots out
  and passes several enum values on one IRI; neither has a test, so the guard
  `project_iris.py:57` could go unnoticed. Add both as passing rows of T4.
- **F3-2** (L2 W2, RISK-7) A refusing row: one slot without `range` in two modules whose
  `default_range` differ.
- **F3-3** (R1-W1) A `python_package` that is not a string (`5`) is a usage error.
- **F3-4** (R2-W2, RISK-3) `--reset-lock` accepts and records a not-migratable change too.
- **F3-5** (R2-S2) `--reset-lock` with `reseeds = true` on a target without `migrations` is a usage
  error.
- **F3-6** (L4 W1) The converter writes and reads the key through
  `GenerationAnnotation.PYTHON_PACKAGE`, not the literal `"python_package"`.
- **F3-7** (L5 W3, R2-S1) `_reset_problems` takes whether `_existing_migrations` found a file
  instead of globbing again.

All seven were fixed in one pass; the new cases passed at once (the behaviour existed), F3-2 was
shown to fail on a wrong expectation, and C3-1's identifier row would be refused without the guard.

Under the floor, to follow-up issues: **L1-W1** `python_package` accepts a Python keyword
(`app.class`): D-2 makes the converter agree with `pydantic_split._dotted_package`, which DEC-8
keeps unedited, so both change together later. **L1-S1** `where()` could use `ids.get`. **L2-W3**
the E-11 feature step cannot tell the folder name from the phrase (`migrations`). **L2-W4** the
skipped project check without the `generate` extra has no test. **L3-W1** (R2-W4 grown) split the
feature by Rule into three feature files and test modules, dropping the `active` dispatch and the
star imports; **L3-W2** one shared `ProjectRun` test helper; **L3-S3** `_refusals`' `None`
convention. **L4-W2** `Entry` as a `NamedTuple` with a kind enum. **L5-S1** one `is_dotted_name`
for the converter and `pydantic_split`; **S2** one LinkML namespace constant; **S3** one
`element_iri` in `schema.py`; **S4** the `reset_changes` field name as a constant; **S5**
`_reset_record` returns, `write_lock` prints; **S6** an options model removes the two
`noqa: PLR0913`; **S7** test constants. Still open from the stages: R1-W3, R1-S1, R2-S3 (tests of
generated defaults, a branching test), and the owner's call on R1-W2 and R2-W3 (E-rows proven at
two tiers). L2 S2 (E-21 untested) does not hold: `E-21-both` is a case of
`test_a_reset_is_refused_when_the_target_keeps_its_data`.

### Stage 1 review (L2+L3): no Critical; under the floor

- **R1-W1** No test feeds a non-string `python_package` (E-1's first branch). To the end-of-epic
  fix pass.
- **R1-W2** The three bad values of E-1 are one equivalence class, tested at unit and feature tier;
  the outline is signed off, so cutting it is the owner's call (offered at the end).
- **R1-W3** E-2 is proven four times; `test_settings_without_a_python_package_leave_it_unset`
  checks a generated default. To the end-of-epic fix pass.
- **R1-S1** `test_a_python_package_that_is_not_a_dotted_name_is_a_usage_error` branches on
  `refused`. To the end-of-epic fix pass.
- For the full review: `schemas.py` writes `"python_package"` where `GenerationAnnotation`
  names it (L4); `cli.py:_python_package` repeats `pydantic_split.py:_dotted_package` (L5).
- `lead-fixed`: the `rp-uml-import` delta's first scenario named module `records` and ended in a
  cut sentence (DD-5).

### Stage 2 review (L2+L3): one Critical, fixed; the rest under the floor

- **R2-C1** (was the reviewer's W1, raised by the lead) "Only the target that declares re-seeding
  is reset" asserted `books.yaml` absent from the errors, which never names it, so the scenario
  proved nothing about the re-seeding target. `lead-fixed`: it now asserts `library.yaml` is not
  refused and its change is accepted (also E-16's "after a reset line printed").
- **R2-W2** No test resets a not-migratable change, which D-5 accepts too. To the end-of-epic fix
  pass.
- **R2-W3** E-11, E-12, E-13, E-19, E-22 and the kept record are proven at unit and feature tier
  (T7 and T8 as planned); like R1-W2, the owner's call.
- **R2-W4** The feature module dispatches two worlds on `library.active` and star-imports
  `reset_lock_steps`. To the end-of-epic full review (L3).
- **R2-S1** `_reset_problems` globs `*.yaml` again instead of using `_existing_migrations`'s result.
  **R2-S2** `reseeds = true` without `migrations` has no usage-error case. **R2-S3** two tests check
  generated defaults (as R1-W3). To the end-of-epic fix pass.

## Open Questions

DEC-1 to DEC-8, RISK-1 to RISK-7: the owner's (`inputs/qa.md`); todos in `tasks.md`.
