# Decisions log: generator-layers

## 2026-12-19, owner ("as you recommend")

- DEC-13 to DEC-17 accepted, the cut of the shared namespace constant (DEC-17) among them.
- Still open: Q-2, the spec scenario with no test (RISK-6), and the invariants INV-1 to INV-4.

## 2026-12-19, PLAN session (planner)

- DEC-13 to DEC-17 added as the planner's choices, each open to the owner's overrule.
- DEC-9 re-shaped by DEC-17: the shared LinkML namespace constant is cut from this EPIC and goes
  back to #695. Why: both ways to share it break something already decided. `checks` importing
  `uml.services.schemas.LINKML_PREFIX` adds the first dependency of the rest of the generator on
  the converter; `uml/` importing from `checks` changes `uml/`, a no-go. The other DEC-9 items
  stay.
- DEC-16 records that #695's kind enum for `Entry` is not taken: DEC-9 did not list it.
- Found while planning: DEC-12 and Q-2 said stage 1 touches no file the client work edits and
  that the EPIC rebases once. `client-for-servers`' `tasks.md` edits `steps.py` (`_client_folder`,
  `_write_typescript`), which stage 1 splits.

## 2026-12-19, gate run 1 revision (planner)

- DEC-12 and Q-2 corrected to the facts above: a rebase is possible in both stages. Q-2's
  options and its recommendation (a) are unchanged; only its reason changed. Q-2 stays open for
  the owner.
- The header's "Not planned" line, "Neither exists yet" and the Appetite's "every task edits a
  manifest input" corrected to the PLAN (tasks 1.1, 1.2 and the docs tasks edit no input).

## Delivery decisions

- **D-13, 2026-12-20 (lead).** `make lint check-quality` runs Xenon with `--max-modules A`. Moving
  B-ranked functions as is made new parts of `checks/hard/`, `checks/boundary/` and `lock/` average
  rank B. Decision: the gate stays; each failing part got private helpers extracted inside the same
  part, no definition moved, no message or behaviour changed. Why: loosening a repository gate is a
  policy change, and the D-2 map must hold. Undo: revert the helper extractions (the gate then
  fails). Stage 2 applies the same rule to every new part.
- **D-14, 2026-12-20 (lead).** Tasks 1.4 and 1.5 could not be seen red first (the stale-manifest
  guard stopped pytest before `make generate`; C3 already existed and no part was over 300 lines).
  Their proof is the final tree: C3, the size guard and the contracts green. Undo: none needed.
- **D-15, 2026-12-20 (lead).** Docs tasks 1.10 and 1.11 went to one builder (same pages, no input
  files), not two.
- **D-16, 2026-12-20 (lead).** Task commits exclude `rp-manifest.json`; the stage close
  regenerates them once (tasks.md 1.12). Checked: the 28 manifests differ from `develop` in
  `inputs` only (DEC-8).
- **D-17, 2026-12-20 (lead).** The PLAN's D-9 and D-11 (`RunOptions`, `_Batch`, `Entry`) are
  hand-written types, which the model guard flags (`test_model_guard.py`, PD-24); the PLAN did not
  list them. Decision: add the three to `HAND_WRITTEN` with a reason each, as the PLAN's DEC-16
  chose these types. `Entry` is plain strings, so it is the weakest entry; moving it to LinkML is
  left to the owner. Undo: declare the three in LinkML and drop the entries.
- **D-18, 2026-12-20 (lead).** Task 2.2: `typescript/generator.py` came to 316 lines against the
  D-2 estimate of 260 (RISK-4). Decision: a new part `presence` (the presence methods as module
  functions taking the view, a name and a type callable), order `render > served > owners >
  generator > presence > files | types`; `generator.py` is 272 lines. Undo: fold `presence` back
  when the generator shrinks.
- **D-19, 2026-12-20 (lead).** Stage 2 builders made the names that cross parts public, as D-1's
  private-name rule says (for example `import_type_checking`, `python_module`, `generator_of`,
  `with_write_forms`); the Xenon rule of D-13 added private helpers inside `roles.py`,
  `aliases.py` and `forms.py`. Undo: none needed.
- **D-20, 2026-12-20 (lead).** Task commits of stage 2 exclude `rp-manifest.json`; the lead ran
  `make generate` once on the merged branch. Checked: the 28 manifests differ from `develop` in
  `inputs` only (DEC-8), no other tracked generated file changed. The scenario "a split is
  regenerated" has no test by DEC-8: this diff is its evidence (RISK-6).
- **D-21, 2026-12-20 (lead).** Task 2.3 made `ToolkitTypescriptGenerator` a dataclass (D-12), which
  the model guard flags (PD-24); the PLAN did not list it. Decision: add it to `HAND_WRITTEN` with a
  reason, as D-17 did for `RunOptions`, `_Batch` and `Entry`. Undo: declare it in LinkML and drop
  the entry.
