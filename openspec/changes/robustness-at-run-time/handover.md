# Hand-over: robustness-at-run-time, stage 2 built, its close open

## Done

- Stage 1 "measured, and the loop keeps serving" (tasks 0.3, 1.1 to 1.7), PR #831.
- Stage 3 "the test-control distribution" (tasks 3.0 to 3.5), PR #841.
- Stage 2 "fewer round trips per write" (tasks 2.0 to 2.3) on `feat/robustness-at-run-time-2`,
  pushed; reviewed (MEDIUM set, `accepted=1`: R-18, fixed) and checked (all items met):
  - a generic replace opens one tenant session and reads once before the write (was up to 4
    sessions and 3 reads); a create with a transformer 2 → 1 sessions; a batch 7 → 1;
  - the stored-file class is looked up once at install, not per batch (3 → 0 per batch);
  - `TenantApi` builds its `TransactionApi` once (DD-14);
  - a missing aggregate now answers NotFound before InvalidBody (DD-15, upgrade note written).

## Decided since the PLAN

DD-1 to DD-16; findings R-1 to R-28 (design.md, Delivery decisions and the review-findings
sections). Stage 2's findings under the floor (R-19 to R-28) are one todo in `tasks.md` Open
issues.

## Open

- **Task 2.4, the stage close**, starts at the coordinator's "you are next" (B14 stage 2 merges
  before #932; #932 re-anchors on it):
  1. Rebase on develop (P-0003). Expect conflicts in `reference/upgrade-notes.adoc` (develop cut
     0.41.0) and `tests/audit/scenario-map.csv` (take develop's, run `make scenario-map`).
  2. CHANGELOG entry under `## [Unreleased]`.
  3. Reindex slot from the coordinator, `make reindex-graph`, GitNexus `detect_changes` (the
     worktree path as repo), release the slot.
  4. `export TMPDIR=/tmp`; `make check-all` once in the background; `make test-containers`.
  5. `openspec validate robustness-at-run-time --strict`;
     `make check-map CHANGE=robustness-at-run-time`.
  6. Update this hand-over, tick 2.4, push, open the PR `perf: open one session per generic
     write` (Why, What, round trips before → after as above, gate results, review line,
     `Refs: robustness-at-run-time stage 2`). PR number to the coordinator, PR text to the owner.
- **Acceptance** (stage 2 is the last stage): `evidence/acceptance.md` is prepared; the owner
  decides demo or skip (the lead recommends skip: a technical EPIC). Say so in the PR.
- **The archive** is a later PR, after the acceptance. The full review (P-0005) runs then.
- **`tasks.md` Open issues** keeps the earlier stages' todos (the `tenancy.py` split, the
  1,000-chapter cost, deleting the test-control shims, RISK-8's note to the consumer).

## Next

Task 2.4 above, in `.worktrees/robustness-at-run-time-2`.

Notes for that session:

- **Re-indexing:** ask the coordinator session for the slot first.
- **Workspace:** `make install` (`uv sync --all-extras`); a bare `uv sync` drops the extras.
- **A rebase that conflicts on generated files:** take develop's `rp-manifest.json`, then
  `make generate` and `make docs-reference` (P-0003).

## Prompt

Act as the team lead. Close stage 2 of openspec/changes/robustness-at-run-time (task 2.4) from
handover.md, in .worktrees/robustness-at-run-time-2, once the coordinator says "you are next".
