# Hand-over: generator-boundary, after stage 3 (the epic's last)

## Done
Stage 3 "the EA drift check and form hints" (tasks 3.1 to 3.5), #854 into `develop`
(`feat: check model drift and generate form hints`, the owner said yes to its text and to the
admin merge on local gates, 2026-12-05), with the end-of-epic review and its fix pass.
Stages 1 and 2: #839, #847 (released in 0.32.0 and 0.33.0).

- `rp-uml2linkml --compare FOLDER` (D-9): `missing` / `changed` / `extra` per schema file, exit 0,
  1 or 2; `write` and the check share `schema_text`; a schema name that is not a plain file name is
  refused through `config.is_plain_name`, which `stage()` also uses.
- Form hints (D-10, DD-18 to DD-20): `extensions/form_hints.py` adds `sh:group` and
  `sh:PropertyGroup`, `shui:readOnly`, `shui:editor`, `shui:viewer`; the names are the generator
  model's enums `FormEditor` and `FormViewer` (fix pass E: the model guard refused a hand-written
  table), the predicates `form_terms.py` constants; hard rule `form_hints` (names, and slot group
  names that are not URL segments); property shapes found by one helper,
  `shacl_constraints.property_shapes`; its own test file and golden (fix pass F).
- Final review over the whole change (DD-9): L1, L3, L4+L5, then L2; fix passes A to F and the
  lead's chores fixed every finding worth doing and the open stage-1 and stage-2 ones
  (design.md "Final review" and the entries after it). Checker: `met=7 not_met=2`, both unmet items
  in fix pass D.
- P-0004: proposal.md reconciled, every row final (stage 3 is #854).
- Section 4.2: notes in `split-the-api-kit`, `typed-ts-client`, `react-layer` `inputs/`.

## Gates (stage 3)
- `make check-all` four runs; the last, on `c8be550a0` (develop `badf9e7aa` + this branch),
  green: quality 43 items, map 7,361 rows, unit 11,592, feature 382, generator 2,875 passed. The
  earlier three each stopped on a defect this stage caused (lint after a rebase; a patch marker and
  the model guard; the extension register), recorded in design.md.
- `make check-spec` green (43 items) on the same head.
- GitNexus: `make reindex` at the end failed inside GitNexus's embeddings phase (`CodeEmbedding`
  duplicated primary key: an external defect, not this repository's); `detect_changes` against
  `origin/develop` on the index of the stage start: 13 affected flows, all generator start-up
  and `generated_by` paths through `config.cli_flags`, beside which `is_plain_name` was added;
  no library flow. The stage-start impact on `write` and `extensions/shacl.py` was LOW.

## Open
- 4.1: the note to MWBv2's owner, through the owner (draft given to the owner in the session;
  nothing sent without consent).
- The archive PR (`spec-stewardship`): sync the three deltas into `openspec/specs/`, move the change
  to `archive/`.
- Under the floor (tasks.md open issues): rename the listing's `ABSENT` (S-L3-1); the other
  todos (deprecated files path and the `schema_structure` shim in 0.34; `examples/first-api` to
  `rp_policy`; F-P1B-018, F-P1B-014; `refresh-surface` disagreement; agents per deployment).
- Lesson for briefs, again: a new module under `extensions/` needs its register entry
  (`test_extension_register.py`: own test file, golden, `generation.adoc#extensions` row); a new
  class in the generator needs LinkML (`test_model_guard.py`); a monkeypatch needs its `# X1`..`X5`
  marker (`test_patch_markers.py`). Name these three in every generator brief.

## Next
The archive PR, after this PR merges; then 4.1 once the owner says yes to the note's text.
