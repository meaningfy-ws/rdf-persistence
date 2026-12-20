# Acceptance report: generator-layers

## 1. In short
The tool that generates a consumer's files (`rdf_persistence_generation`) had eight code files of 400 to 800
lines each, which no one could read at a glance and which a size check only stopped from growing. Each is now
a small package of parts of at most 300 lines, with one order rule per package. Nothing the generator writes
has changed. The size check's list of exceptions no longer names the generator.

## 2. What was done
- **Stage 1**, the checks and the run: `checks/hard`, `checks/boundary`, `steps` and `lock`, plus three small
  clean-ups of #695 (`project_iris`, the `pipeline` options, `lock_step`). PR #1095.
- **Stage 2**, the renderers: `extensions/pydantic_split`, `extensions/typescript`, `extensions/asciidoc`
  and `components`, plus #698 item 1 (`ToolkitTypescriptGenerator` takes its source folder when built).
  PR #1104.

## 3. How it was done
Each module became a package at the same dotted path. Each part holds one concern, and no old path re-exports
anything. Builders worked in their own worktrees and ran `make generate` there, so the proof is the
regenerated tree, not a new test.

## 4. Decisions to vet
- D-17 and D-21: `RunOptions`, `_Batch`, `Entry` and `ToolkitTypescriptGenerator` are hand-written types listed
  in the model guard's allow-list. `Entry` is plain strings, the weakest entry. Recommendation: keep; move to
  LinkML only if a later change touches the model.
- D-18: a `typescript/presence` part, so `generator.py` stays at 272 lines. Recommendation: keep.
- D-13: Xenon's rank gate stayed and private helpers were extracted inside parts instead of loosening it.
  Recommendation: keep.
- DEC-13 to DEC-17 (the planner's choices) were not overruled.

## 5. Demo and assessment
No demo: no behaviour changes. The evidence is the stage-close diff of each stage (D-16, D-20): after
`make generate`, the 28 `rp-manifest.json` files differ from `develop` in `inputs` only, and no other tracked
file changes. The scenario "a split is regenerated" has no test by DEC-8 (RISK-6); this diff is its evidence.
The scenario "the size guard after the last stage" holds: `CEILINGS` has no generator row, and no module of
the generator outside `generated/` exceeds 300 lines (largest: `pipeline.py`, 300). Result: pass. Gates on the
stage 2 head: `make check-all` green, `make check-architecture` 58 kept and 0 broken, `make check-docs` green.

## 6. Measurements
Eight modules of about 3,900 lines became parts of at most 300 lines; eight `CEILINGS` rows removed; 0 broken
import contracts; 0 generated files changed.

## 7. Left open
- Findings under the floor (four of stage 1, nine of stage 2, no Critical): #1105.
- #818 keeps the layer half; #629 and #695 keep their open items (the shared namespace constant of DEC-17
  goes back to #695); #698 item 2 is not this change's.
- CI test lanes were still pending when stage 2 merged (merge-on: local-gates).
- A consumer importing a deep generator path would break (RISK-5, assumed none; the CHANGELOG names the new paths).

## 8. Your answer
Given by the owner on 2026-12-20 (`accept all`); recorded in `acceptance.md`.
