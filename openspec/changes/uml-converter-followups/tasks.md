> Derives from: EPIC `uml-converter-followups` ([proposal.md](proposal.md#key-decisions), #590). Decisions: DEC-1 to DEC-10 (accepted by the owner, 2026-12-01), design.md PD-1 to PD-8.

Each task names its decisions and tests ([design.md#test-design](design.md#test-design)) and writes
its failing or guarding test first (R-0003); for a split, the first test is S5 with the module
taken out of `OVERSIZED` (red). No golden is refreshed: a task whose golden changes stops and
reports to the lead ([design.md#pd-1](design.md#pd-1)). A new or renamed test gets its
`tests/audit/scenario-map.csv` row in the same commit ([design.md#pd-5](design.md#pd-5)); "the
tests that import it" means the files `rg -l "uml\.<module>" tests` lists on the stage's base.

**Every building task edits the generator package, an input of all 28 `rp-manifest.json` files.**
Until `make generate` runs, every pytest session in that worktree stops. So each building task
runs in its own worktree (`.worktrees/uml-converter-followups-<task>`, from the stage branch),
runs `make install`, then `make generate` before its first test and again after its last edit, and
commits the regenerated manifests with the code. Only the manifests' `inputs` entries may change;
any other diff under `**/generated/**` stops the task. The lead brings each commit onto the stage
branch. The builder guards of `AGENTS.md` (*Guards for builders*) go into every brief word for word.

**Every stage** starts on a fresh `develop` (branch `refactor/uml-converter-followups-stage-<n>`)
with `git log f3f2819b3..origin/develop -- rdf_persistence_generation/uml/` read and, when it is not
empty, the triage and [design.md#module-map](design.md#module-map) reconciled first
([RISK-2](design.md#risk-2)); then `make reindex` and GitNexus impact per
[design.md#pd-8](design.md#pd-8). Every stage closes with `make check-all`, `make
check-generated`, `detect_changes`, one review pass and a PR into `develop`.

## 0. Before stage 1 (lead)

- [x] 0.1 Comment on #590 (R-0012): the triage, each item planned or dropped with its reason
  ([inputs/qa.md#triage](inputs/qa.md#triage)), and that the owner brought I-15 in (DEC-2).

## 1. Stage 1: structure items and guards

- [x] 1.1 Guards and map ([PD-5](design.md#pd-5), S3, S5, S6). Layer: tests; no generator file,
  so no `make generate`. Files: `test_uml_context_writes.py` (S3, S6), `test_uml_ea_terms.py`
  (S6), `test_uml_passes_pure.py` (S6), `test_uml_module_size.py` (S5, new; `OVERSIZED` = the
  seven of the module map), `tests/audit/scenario-map.csv` (the 11 rows of I-16, rows of every new
  test). Acceptance: S3, S5, S6 green on today's code; `make refresh-map` exits 0.
- [x] 1.2 Constants ([PD-2](design.md#pd-2) I-6 to I-8, S2, S4), after 1.1. Files: `packages.py`,
  `modules.py`, `qea.py`, `convert.py`, `ea_terms.py`, `shapes.py`, `links.py`, `multiplicity.py`,
  `test_uml_packages.py` (S2 first, red), `test_uml_ea_terms.py` (S4 first, red), the map row of S2.
  Acceptance: S1, S2, S4 green; `PATH_SEPARATOR` and the value `2` defined once below `uml/`.
- [x] 1.3 Dead state and small shapes ([PD-2](design.md#pd-2) I-9 to I-14, I-21), after 1.2.
  Files: `layout.py`, `convert.py`, `xsd_types.py`, `aggregates.py`, `classes.py`,
  `test_uml_definitions.py`, `test_uml_pass_signatures.py`. Acceptance: S1 green; `convert.py`
  holds no `noqa: PLR0913`; `make lint`.
- [x] 1.4 `ctx.classified` ([PD-3](design.md#pd-3), DEC-3), after 1.3. Files: `context.py`,
  `convert.py`, `classes.py`, `links.py`, `mixins.py`, `roles.py`, `tags.py`, `workflows.py`,
  `xsd_types.py`, `test_uml_roles.py`, `test_uml_context_writes.py` (the new S7 case first).
  Acceptance: S1, S7, every `test_uml_*.py` green; the seven attributes declared once.

## 2. Stage 2: the layers

- [x] 2.1 Layers ([PD-6](design.md#pd-6), DEC-8, DEC-9), after the GitNexus answer for the 21
  modules. First: `.importlinter`'s `uml-layers` and the purity test's (a) rewritten (red).
  Files: `uml/models/`, `uml/adapters/`, `uml/services/`, `uml/entrypoints/` (each with an empty
  `__init__.py`); the 21 modules of the module map's last row, moved with `git mv`, bodies
  unchanged but their imports; every importer in `uml/` and the 35 test files;
  `.importlinter`; `pyproject.toml` (`rp-uml2linkml`); the S7 exemption paths. Acceptance: S1, S5 to
  S7, the purity test green; `make check-architecture` green with both contracts;
  `rp-uml2linkml --help` runs.

## 3. Stage 3: the reader

- [x] 3.1 `adapters/qea/` ([PD-7](design.md#pd-7) row `qea`, DEC-10). First: `qea` out of
  `OVERSIZED` (S5 red); S1's reader goldens green before. Files: `uml/adapters/qea/*.py`, `qea.py`
  (removed), its importers (`entrypoints/cli.py`, the tests), `.importlinter`, the purity test,
  `docs/modules/ROOT/pages/howto/uml-to-linkml.adoc` (the reader's path), `CHANGELOG.md`
  (*Unreleased*, *Changed*). Acceptance: S1, S5 green; `make check-docs` green.

## 4. Stage 4: the aggregate pass

- [x] 4.1 `services/aggregates/` ([PD-7](design.md#pd-7) row `aggregates`). First: `aggregates`
  out of `OVERSIZED` (red). Files: `uml/services/aggregates/*.py`, `aggregates.py` (removed),
  `convert.py`, the tests that import it (`test_uml_aggregates*.py`, `test_uml_pass_signatures.py`),
  `.importlinter`, the purity test. Acceptance: S1, S5, `test_uml_aggregates*.py` green.

## 5. Stage 5: classes and links

- [x] 5.1 `services/classes/` ([PD-7](design.md#pd-7) row `classes`). First: `classes` out of
  `OVERSIZED`. Files: `uml/services/classes/*.py`, `classes.py` (removed), `convert.py`, `mixins.py`
  if it imports one, the tests that import it, `.importlinter`, the purity test. Acceptance: S1, S5.
- [x] 5.2 `services/links/` ([PD-7](design.md#pd-7) row `links`), after 5.1 (both edit
  `convert.py`'s imports). Files: `uml/services/links/*.py`, `links.py` (removed), `convert.py`, the
  tests that import it, `.importlinter`, the purity test. Acceptance: S1, S5.

## 6. Stage 6: conventions, workflows, convert, toolkit slots

- [x] 6.1 `services/conventions/` ([PD-7](design.md#pd-7) row `conventions`). First: out of
  `OVERSIZED`. Files: its package, `conventions.py` (removed), `convert.py`, `entrypoints/cli.py`,
  the tests, the two contracts' lists. Acceptance: S1, S5.
- [x] 6.2 `services/workflows/` (row `workflows`), after 6.1. Files: its package, `workflows.py`
  (removed), `convert.py`, the tests, the lists. Acceptance: S1, S5.
- [x] 6.3 `services/schemas.py` (row `convert`), after 6.2. First: `convert` out of `OVERSIZED`.
  Files: `services/convert.py` (moved from `uml/convert.py`), `services/schemas.py`, the tests, the
  lists, S7's exemption path. Acceptance: S1, S5, S7; `OVERSIZED` is empty.
- [x] 6.4 `services/member_roles.py` (row `toolkit_slots`), after 6.3. Files:
  `services/toolkit_slots.py`, `services/member_roles.py`, the tests that import them.
  Acceptance: S1; `test_uml_toolkit.py` green.

## 7. Stage 7: indexes

- [x] 7.1 Indexes ([PD-4](design.md#pd-4), DEC-4, DEC-5). Files: `services/layout.py`,
  `services/shared_slots.py`, `services/toolkit_slots.py`. First: S1 and `test_uml_aggregates*.py`
  green before. Acceptance: the same green after; `_used_in` gone; one `by_label` per `lay_out`;
  one `slot_by_uri` per usage in `split_toolkit`.
- [ ] 7.2 Close (lead): comment on #590 what each stage did; close #590 when the last PR merges
  (stage 8's, D-13).

## 8. Stage 8: the toolkit port and the layer order (D-13, added by the owner)

- [ ] 8.1 Port ([D-13](design.md#d-13), DEC-8). First, red: `uml-layers` reordered to
  entrypoints, adapters, services, models, and the purity test's layer expectation with it
  (`make check-architecture` fails on `services/context.py` and `services/convert.py`). Files: a
  `Protocol` of the toolkit lookups the services use, in `services/` (beside `context.py`);
  `services/context.py`, `services/convert.py` and every service annotation typed by the port;
  `adapters/toolkit.py` implements it unchanged; `entrypoints/cli.py` and the tests that build a
  `Toolkit` keep importing the adapter; `.importlinter`; `test_uml_passes_pure.py`. Acceptance:
  S1, every `test_uml_*.py`, `make check-architecture` green with the new order; no service
  imports `uml.adapters`.

## Parallel work

`toy-service-without-workarounds` edits `rp_api_entrypoints.yaml` and runs `make generate`;
`batch-class-reads` edits the library's `rdf_persistence/api/services/aggregates.py`. Neither
edits `uml/`, its tests, `.importlinter`'s `uml` contracts or `howto/uml-to-linkml.adoc`. Both may
edit `CHANGELOG.md` (*Unreleased*) and `pyproject.toml`: a text conflict there is merged by hand,
keeping both entries. **Shared generated files:** the 28 `rp-manifest.json` files (this change
rewrites every `uml/` input path and hash; the other its schema's entries and the API's generated
files). **Rebase rule:** whichever merges second rebases on `develop`; on a conflict in a manifest
or any `**/generated/**` file, take `develop`'s version, finish the rebase, run `make generate` once
and commit the result; `make check-generated` proves it. Never resolve a hash by hand.

## Open issues (R-0012)

- [ ] #590: commented by 0.1, closed by 7.2.
- [ ] Later change: DEC-7 and DEC-8 for `rdf_persistence_generation/` outside `uml/` and for
  `rdf_persistence/`. The owner chose (7.2) an issue of its own, opened at the close.
- [ ] The converter's floor items (design.md, the stage floors and the full review): an issue of
  their own, opened at the close (D-13).

## Roadmap

- [x] 0.1 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 2.1 · [x] 3.1 · [x] 4.1 · [x] 5.1 · [x] 5.2 ·
  [x] 6.1 · [x] 6.2 · [x] 6.3 · [x] 6.4 · [x] 7.1 · [ ] 7.2 · [ ] 8.1

## Verification

Builders: their test file, `make lint`, then `make test-changed check-quality` once in the
background, in their own worktree after `make generate`. The lead, per stage: `make check-all`,
`make check-generated`, S1 unchanged, `make check-docs` when a page changed, `openspec validate
uml-converter-followups --strict`.
