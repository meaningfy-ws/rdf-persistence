# Hand-over: model-extension, stage 1 (challenged, waiting for its merge turn)

Written 2026-12-07 by the stage 1 lead. This is a mid-stage note, not the merge note: the stage's
PR is not open yet. Stages 2 and 3 are in the deferred pool (D-12); the EPIC stays open.

## Where it stands

- Branch `feat/model-extension-1`, worktree `.worktrees/model-extension-1`, rebased on `develop`
  `3582178be` (#944, with B6 stage 5); not pushed.
- **Build done**: tasks 0.2 and 1.1 to 1.7 ticked (1.7 is #762).
- **Challenge done.** Review set on `d6f2f7461` (L1 alone, L2+L3, L4+L5): no blocker; the floor
  is D-16 (F-1 to F-10 accepted and fixed in one pass, the rest declined with reasons). D-15's ask
  (1.7's tests written after the code) was checked: TC-1.7-3 passed with `transaction=` ignored
  and was fixed. Checker: two misses fixed (three stage 1 scenarios had no test naming them;
  three changed how-to pages re-checked and dated). `make check-docs` passed.
- **Full gate not yet passed.** Four `make check-all` runs before the last rebase found stage 1
  gaps the cut run of the build had not reached, each fixed by a builder: the shape snapshot, the
  recorded faces and four module size ceilings (D-17); an order-dependent `a_part_of` helper
  (`1aa6cac76`); the metamodel's first `value_bounds` conformance case and its SHACL component
  (`13f16bb1a`, `b7c903d02`). The fourth run passed every lane up to the generator lane, which
  these last two commits fix. The fifth run, on the rebased head, was stopped at the
  coordinator's request: it was not B12's turn.
- The coordinator's merge order before B12: B7 stage 2b → #951 → #939 and #942 → B11 stage 1.

## Next session, in order

1. Wait for the coordinator's "B12 is next".
2. `git fetch`; rebase onto `develop` (P-0050). At each stop, delete the conflicted generated
   files (`*/generated/*`, the manifests included; P-0003) and run `make generate`, then
   continue; `git checkout --ours` is refused by the `no-shell-edits` hook. CHANGELOG: keep both
   sides under `## [Unreleased]`. Then `make generate` and `make scenario-map` (D-8) once more.
3. `export TMPDIR=/tmp`; `make check-all` once, in the background (no adapter changed: no
   `make test-containers`). It runs the lanes in order and stops at the first failure.
4. `make check-map CHANGE=model-extension`: expect only the 10 scenarios of stages 2 and 3 (the
   pool): rp-discussion 2, rp-generation 3, rp-metamodel 1, rp-service-api 2, rp-uml-import 2.
5. Ask the coordinator for the reindex slot; `make reindex-graph`; tell it when done;
   `detect_changes`.
6. This note rewritten as the merge note (a draft is in the worktree's `temp/handover.md`), the
   last commit; push; PR (Why, What, the gate report, `tester: no, no Invariants row and no D-n
   asks`, `Closes #762`, `Refs: model-extension stage 1`). PR text to the owner, number to the
   coordinator.

## Open, for the owner

- Whether TC-1.5-6's collection-guard half needs a toy prefix (D-15 says no).
- An upgrade note for RISK-2 and RISK-3 at the next release (`reference/upgrade-notes.adoc`).
- A full check of `howto/store-and-read.adoc`, so its `:page-checked:` can move (a follow-up).
- The size ceilings D-17 raised; `discussion.py` (444 lines) has an open issue to split.
