> Derives from: EPIC `uml-converter-restructure` ([proposal.md](proposal.md)); issue #343.

Each task names its decisions (`design.md#pd-n`) and its tests (`design.md#test-design`) and writes
its failing or characterising test first (R-0003). A golden is never refreshed in a commit that
moves code; a task whose golden changes stops and reports to the lead.

**Every building task edits the generator package, an input of the `rp-manifest.json` files.** It
runs in its own worktree (`.worktrees/uml-converter-restructure-<task>`, from the stage branch),
runs `make install`, then `make generate` before its first test and again after its last edit,
and commits the regenerated manifests with the code. Only the manifests' `inputs` entries (paths
and `sha256`) may change, and in 2.3 the generation model's files for `UmlBases`; any other diff
under `**/generated/**` stops the task. The lead brings each commit onto the stage branch.

## 0. Before stage 1 (lead)

- [x] 0.1 Branch `feat/uml-converter-restructure-stage-1` off a fresh `develop`; check that no
  change merged since 6d5187e5 edits `rdf_persistence_generation/uml/` (`design.md#risk-1`) and, if
  one did, reconcile `design.md#pd-3` to `#pd-9` as a delivery decision; `make reindex`, GitNexus
  impact on `convert`, `collect_elements`, `package_paths`, `Composed` (HIGH or CRITICAL goes to
  the owner).
- [x] 0.2 Comment on #343 (R-0012): the items already done and by which PR
  (`inputs/qa.md#what-the-code-check-found-item-by-item-develop-6d5187e5`, `proposal.md#key-decisions`
  DEC-1), and that this change plans the rest.

## 1. Stage 1: homes for code that lacks one (one PR)

- [x] 1.1 Characterisation (`design.md#pd-1`, S1, S2). Layer: tests. Files:
  `tests/generator/unit/test_uml_qea_characterisation.py` (new),
  `tests/generator/unit/test_uml_characterisation.py` (six drawings added),
  `tests/generator/fixtures/uml/characterisation/*.txt`. Commit alone. Acceptance: eight new
  goldens (two reader, six drawings; ten as delivered, `design.md#d-4`); a plain run writes nothing.
- [x] 1.2 `uml/definitions.py` (`design.md#pd-2`, S4), after 1.1. Files: `definitions.py` (new),
  `classes.py`, `slots.py`, `links.py`, `conventions.py`, `convert.py`, `aggregates.py`,
  `tests/generator/unit/test_uml_definitions.py` (first, red). Acceptance: S1, S2, S4 and every
  `test_uml_*.py` green; the `\r\n` normalisation of a note is written in `definitions.py` only.
- [x] 1.3 Split `slots.py` (`design.md#pd-3`), after 1.2. Files: `multiplicity.py`, `shapes.py`,
  `xsd_types.py`, `shared_slots.py`, `toolkit_slots.py` (new), `slots.py`, `convert.py`,
  `links.py`, `aggregates.py`, `conventions.py`, the three test files of
  `design.md#test-design`. First: S2 green on the unsplit code (it is the move's test).
  Acceptance: S1, S2 green; no module imports a moved name from `slots.py`.
- [x] 1.4 `uml/layout.py` (`design.md#pd-4`), after 1.3 (it imports `shared_slots`). Files:
  `layout.py` (new), `convert.py`. Acceptance: S1, S2, `test_uml_golden.py` green; `convert.py`
  defines none of PD-4's names.
- [x] 1.5 Purity (`design.md#pd-8`, S5), after 1.4. Files: `.importlinter`,
  `tests/generator/unit/test_uml_passes_pure.py` (first: red until the contract exists).
  Acceptance: S5 green; `make check-architecture` green.
- [x] 1.6 Stage close (lead): `make check-all`, `make check-generated` (`design.md#error-matrix`,
  every row of `#test-design` so far), review set, PR.

## 2. Stage 2: one owner per rule, `UmlBases`, indexes (one PR)

- [x] 2.0 Stronger characterisation (`design.md#d-7`), on the stage-2 branch from the merged
  `develop`, before 2.1, committed alone. W3: `reader_excluded` gains a second package named `b`
  elsewhere in the tree (e.g. `Lib/c/b`) so the readings with `("a/b",)` and `("b",)` differ. W2:
  `toolkit_slots` gains a lone self role on a collection (a class with the reference-collection
  mixin) and an attribute on a real toolkit slot IRI. Golden refreshed on unchanged code only.
- [x] 2.1 `uml/packages.py` (`design.md#pd-5`, S3), after 2.0. Files: `packages.py` (new), `qea.py`, `modules.py`,
  `convert.py` (and its module docstring, which still names `slots` and `modules` for the passes
  now in `shapes`, `shared_slots`, `toolkit_slots`, `layout`: `design.md#d-7` W5), `.importlinter`,
  `test_uml_passes_pure.py` (`PASS_MODULES`),
  `tests/generator/unit/test_uml_packages.py` (first, red). Acceptance: S1, S2, S3, S5 green;
  `is_within` defined once under `uml/`.
- [x] 2.2 `uml/connectors.py` (`design.md#pd-5`, S3), beside 2.1 (shared files: the two purity
  lists only; the lead merges 2.1 first). Files: `connectors.py` (new), `links.py`,
  `aggregates.py`, `classes.py` (`_admit`'s docstring), `.importlinter`, `test_uml_passes_pure.py`,
  `tests/generator/unit/test_uml_connectors.py` (first, red). Acceptance: S2's `association_class`
  golden unchanged, or `design.md#error-matrix`'s fallback applied and reported.
- [x] 2.3 `UmlBases` (`design.md#pd-6`, S6), after 2.2. Files:
  `rdf_persistence_generation/model/rp_generation.yaml`, its generated files (by `make
  generate`), `mixins.py`, `classes.py`, `shapes.py` (`Usage`'s docstring),
  `tests/generator/unit/test_uml_toolkit.py` (S6 first, red). Acceptance: S2, S6 green; the
  generated diff holds `UmlBases` and its two slots only (`design.md#risk-4`).
- [x] 2.4 Indexes (`design.md#pd-7`), after 2.1 and 2.2. Files: `aggregates.py`, `convert.py`,
  `layout.py`, `slots.py`, `xsd_types.py`, `qea.py`. First: S1, S2, `test_uml_aggregates*.py`
  green on the code before. Acceptance: the same green after; each index of PD-7's table built
  once per pass. Also (`design.md#d-7` W1): `xsd_types._typed`, whose only caller is `slots.py`,
  becomes public (`attribute_range`), since 2.4 changes its signature anyway.
- [ ] 2.5 Stage close (lead): `make check-all`, `make check-generated` (`design.md#error-matrix`),
  review set, PR.

## 3. Stage 3: passes return values (one PR)

- [ ] 3.1 Guard first (`design.md#pd-9`, S7), on the stage-3 branch from the merged `develop`.
  File: `tests/generator/unit/test_uml_context_writes.py`, committed `xfail(strict=True,
  reason="until 3.2")` (red today: `classes.py` and `toolkit_slots.py` write `Context`, and
  `classes.mark_abstract_roots` sets `is_abstract_root`).
- [ ] 3.2 Return values (`design.md#pd-9`), after 3.1. Files: `context.py` (`Classified`),
  `classes.py`, `toolkit_slots.py`, `convert.py`, `mixins.py` if it reads a renamed name; remove
  3.1's mark. Acceptance: S1, S2, S7, `test_uml_pass_signatures.py` and every `test_uml_*.py`
  green.
- [ ] 3.3 Stage close (lead): the docstring chores of `design.md#d-10` (W1, S1, S2); `make check-all`, `make check-generated` (`design.md#error-matrix`),
  end-of-epic review set, PR; comment on #343 what each stage delivered and close it when the PR
  merges (R-0012).

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 2.0 · [x] 2.1 ∥ 2.2 ·
  [x] 2.3 · [x] 2.4 · [ ] 2.5 · [ ] 3.1 · [ ] 3.2 · [ ] 3.3

## Verification

Builders: `make test-changed check-quality` in their own worktree after `make generate`. The lead,
per stage: `make check-all` and `make check-generated` (it regenerates and fails on any diff under
`**/generated/**`), S1 and S2 unchanged, `openspec validate uml-converter-restructure --strict`.
The PLAN is gated (`evidence/clarity-gate.md`).
