> Derives from: EPIC `generation-across-targets` (proposal.md), issues #648, #649, #651. Decisions: DEC-1 to DEC-8 (proposal.md), D-1 to D-7 (design.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background, after its edited test files are green; no
`make test-changed`, no `make test-seed` (P-0049). Commit body `Refs: generation-across-targets
<task> <D-n>`. Builders never commit. Three stages, one PR each (DEC-1), each on the `develop`
that holds the one before (D-7).

AGENTS.md, word for word: **Guards for builders** (the machine is shared; the heavy lanes share
the machine's core slots,
[`develop/testing.adoc#test-control`](../../../docs/modules/ROOT/pages/develop/testing.adoc)):
never run by hand `make test-fast` (it runs only as `make
test-changed`'s fallback), `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv
sync` in a shared worktree. A task that edits a file listed under `inputs` of an
`rp-manifest.json` (the generator package, `rdf_persistence/schema/services/` `schema.py` and
`schema_structure.py`) stops every pytest session until `make generate` runs: its brief says so,
and its builder works in its own worktree and runs `make generate` there.

**`rp-manifest.json` inputs.** Every task below edits the generator package
`rdf_persistence_generation/` (tasks 1.1, 2.1 and 3.1 also edit `model/rp_generation.yaml`), an
input of the manifests: until `make generate` runs, every pytest session in that worktree stops.
Each builder works in its own worktree and runs `make generate` there; the lead runs `make
generate` in the stage worktree after merging each task, and does tasks 1.1, 2.1 and 3.1 (the
model) alone, before any other builder of the stage starts. No task edits `schema.py` or
`schema_structure.py`, nor `hard.py`, `pydantic_split.py`, `steps.py` or `lock.py` (DEC-8).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): a builder lists its
new test ids; the lead adds the rows in each stage's last task.

## 0. Before each stage

- [x] 0.1 Branch `feat/generation-across-targets-<n>` from `develop` (stage 2 and 3: holding the
  stage before), `make reindex`, GitNexus impact on the symbols the stage edits (stage 1:
  `load_settings`, `_write_module`, `_root`; stage 2: `lock_problems`, `write_lock`,
  `_change_problems`, `generate`, `Run`; stage 3: `generate`, `_run_target`, `_run`); a HIGH or
  CRITICAL result goes to the owner. Re-count the lines of every module the stage edits (each
  stays under 300; if `module-size-and-layers` stage 1 has merged, `make check-quality` holds
  them). Accept: the impact results are in the stage's report.

## 1. Stage 1: a converted model names its package (#648)

- [x] 1.1 The setting (model; [D-1](design.md#d-1), DEC-2). Lead, alone. File:
  `rdf_persistence_generation/model/rp_generation.yaml` (`UmlSettings.python_package`), then
  `make generate`. Test first: in `tests/generator/unit/test_uml_cli.py`, `UmlSettings` built
  without `python_package` has it `None`. Accept: it passes; the regenerated diff adds that one
  slot and nothing else.
- [x] 1.2 The converter writes it (services, entrypoints; [D-2](design.md#d-2), DEC-2). Files:
  `rdf_persistence_generation/uml/entrypoints/cli.py`, `uml/services/schemas.py`,
  `tests/generator/unit/test_uml_cli.py`, `tests/generator/unit/test_uml_write.py`. Test first:
  T1 (E-1 for each of `app/domain`, `app..domain`, `1app.domain`, a positive case
  `app.domain.generated`; the annotation on every module and the root; no key, no annotation).
  Accept: T1 passes; T3 (`test_uml_golden.py`) passes unchanged.
- [x] 1.3 The reuse end to end (feature; T2), after 1.2. Files:
  `tests/generator/feature/generation_across_targets.feature` (the first `Rule` of
  `features/generation_across_targets.feature`, verbatim), `tests/generator/feature/test_generation_across_targets.py`
  (new; a two-target project in `tmp_path`, converted as `test_uml_import.py` converts, then
  `rp-generate` through its `main`). Accept: the scenarios pass; E-3 (a key unlike the target's
  package) fails the import check naming the module.
- [x] 1.4 Docs and map (lead or docs builder). Files: `docs/modules/ROOT/pages/howto/uml-to-linkml.adoc`
  (the settings file's `python_package` key), `reference/uml-conventions.adoc#module-kind` (lines
  953-955: the converter writes it when the key is given), `architecture/generation.adoc#value-modules`
  (line 527, *Across targets*: "gets no `python_package` from the converter: add the annotation by
  hand" becomes the settings key), `CHANGELOG.md` (*Unreleased*),
  `tests/audit/scenario-map.csv`. Accept: `make check-docs`, `make check-map` green.

## 2. Stage 2: the lock reset (#651)

- [x] 2.1 The record and the key (model; [D-1](design.md#d-1), DEC-6, DEC-7). Lead, alone. File:
  `rp_generation.yaml` (`SchemaLock.reset_changes`; `GenerationTarget.reseeds`, no `cli_flag`
  annotation), then `make generate`. Test first: in `tests/generator/unit/test_lock_step.py`, a
  `SchemaLock` read from a lock text without the field has it `None` (an existing lock still
  loads); in `tests/generator/unit/test_generate_config.py`, an entry with `reseeds = true` reads
  as `True`, one without it as not set, and `cli_flags()` lists no `reseeds` flag. Accept: they
  pass; the diff adds two slots; `config.py` changes only if its known keys are hand-listed.
- [x] 2.2 The flag and the step ([D-5](design.md#d-5), DEC-5, DEC-6, DEC-7). Files:
  `rdf_persistence_generation/cli.py`, `pipeline.py` (`Run.reset_lock`, `generate(...,
  reset_lock=)`), `lock_step.py`, `tests/generator/unit/test_lock_step.py` (with
  `lock_helpers.py`), `tests/generator/unit/test_generate_cli.py`. Test first: T7 (E-10 to E-12,
  E-14, E-15, E-19, E-21, the record carried at the same version and dropped at another) and T8's
  E-13 and E-22.
  Accept: they pass; every existing test of both files passes unchanged.
- [x] 2.3 The scenarios end to end (feature; T8), after 2.2. Files: the third `Rule` of the
  feature file, verbatim, into `tests/generator/feature/generation_across_targets.feature`; its
  steps in `test_generation_across_targets.py` (a project in `tmp_path` with `migrations`).
  Accept: every scenario passes.
- [x] 2.4 Docs and map. Files: `docs/modules/ROOT/pages/howto/migrate.adoc` (a section "Accept a
  change at the same version, for a project that re-seeds": the flag, when it is refused, the
  record, the consequence for stored data, RISK-3; the table of §2 gains the row),
  `user-manual/generate.adoc` (*Configure it*: the `reseeds` key; *Command-line options*:
  `--reset-lock`), `CHANGELOG.md`, the map. Accept: `make
  check-docs`, `make check-map` green.

## 3. Stage 3: one IRI, one element, across the project (#649)

- [x] 3.1 The rule (model; [D-1](design.md#d-1), DEC-4). Lead, alone. File: `rp_generation.yaml`
  (`HardRule.project_iri`), then `make generate`. Accept: the diff adds one value.
- [x] 3.2 The check ([D-3](design.md#d-3), [D-6](design.md#d-6), DEC-3). Files:
  `rdf_persistence_generation/checks/project_iris.py` (new),
  `tests/generator/unit/test_project_iris.py` (new; schemas written to `tmp_path` and loaded with
  `load_schema`). Test first: T4, a positive and a negative case per rule, including two classes
  on one IRI in one module (E-18) and a clash naming a toolkit module outside `base`, named by its
  `id` (E-20). Accept: T4 passes.
- [x] 3.3 The pipeline ([D-4](design.md#d-4)), after 3.2. Files: `pipeline.py`, `cli.py`,
  `tests/generator/unit/test_generate_cli.py`; the second `Rule` of the feature file into the
  feature, its steps in `test_generation_across_targets.py`. Test first: T5 (a project check
  sees every target's view; it runs only when every target passed; its problem stops the publish;
  it runs under `--check`; E-9), T6, T8's E-16. Accept: they pass.
- [x] 3.4 Docs and map. Files: `user-manual/generate.adoc` (a section on the project check, its
  rule and its message), `architecture/generation.adoc` section `[#hard-check]` (line 198: the
  rule `project_iri`, run once over every target), `CHANGELOG.md` (**BREAKING**: a clash across
  targets, and one inside a single target or module, such as two classes on one `class_uri`, is
  now refused), the map. Accept: `make
  check-docs`, `make check-map` green.

## Roadmap

- [x] owner decides DEC-1 to DEC-8, RISK-1 to RISK-7, the scenarios · [x] 0.1 · [x] 1.1 · [x] 1.2 ·
  [x] 1.3 · [x] 1.4 · [x] review ∥ checker · [x] `make check-all` · [x] PR 1 (#678) · [x] 0.1 ·
  [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] review ∥ checker · [x] `make check-all` · [x] PR 2
  (#681) · [x] 0.1 · [x] 3.1 · [x] 3.2 · [x] 3.3 · [x] 3.4 · [x] full review ∥ checker ·
  [x] `make check-all` · [x] PR 3 (#684)

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner decides DEC-1 to DEC-8 and RISK-1 to RISK-7** (`inputs/qa.md` Q-1 to Q-17), before
  the first brief. Why: the planner proposed them without the owner; DEC-3 (which pairs are
  refused), DEC-6 (the reset's guard, Q-10: a migration file only, the `reseeds` key only, or
  both, recommended; the PLAN is written for both) and RISK-3 (a reset on stored data) are the owner's.
- [x] **Owner signs off the scenarios** (`features/generation_across_targets.feature`, the spec
  deltas; Q-18). Why: they are what each stage must prove.
- [x] **Order against `module-size-and-layers`** (DEC-8). Why: if it merges first, its size guard
  applies to the new module and every edited one; nothing here grows a ceiling-listed module.
  This change merged first; every edited module is under 300 lines (`pipeline.py` 285).
- [x] **Issues #648, #649, #651**: comment and let each stage's PR close its issue. Why: each
  offered options; the comment names the one taken (DEC-2, DEC-3, DEC-5) and the No-gos.
- [ ] **Consumer trace (D-12)**: tell the first consumer the change id and the release, so it sets
  `python_package` in its settings file, replaces its lock deletion with `--reset-lock` in its
  runbook, and may drop its own IRI guard test. Why: each issue's "Until then". The note is
  drafted (`evidence/consumer-note.md`); the owner sends it, with the release that ships it.
- [x] **Follow-ups under the floor** (design.md, full review section): file them as issues, the
  feature split by Rule and the one dotted-name test with a keyword check first. Why: each is
  below Critical and was not done here. Filed as #695.

## Verification

Builders: their edited test files and `make lint check-quality`. The lead: `make check-all` per
stage (no adapter change, so no `make test-containers`); the checker: `make check-docs`, `make
check-map`; `openspec validate generation-across-targets --strict`. Success: T1 to T8 green, the
scenarios mapped, the generated diffs limited to D-1's three additions. Failure shows as a red
golden (T3), a toolkit fixture refused by `project_iri` (RISK-4), or an unmapped test.
