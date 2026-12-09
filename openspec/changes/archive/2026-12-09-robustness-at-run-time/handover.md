# Hand-over: robustness-at-run-time, archived

Archived 2026-12-09: accepted without a demo by the owner, the full review run and its three fixes
made (design.md, The epic's full review), every open todo moved to #1051 to #1057. The sections
below are the hand-over of the stage 2 close, kept as they were.

## Done

- Stage 1 "measured, and the loop keeps serving" (tasks 0.3, 1.1 to 1.7), PR #831.
- Stage 3 "the test-control distribution" (tasks 3.0 to 3.5), PR #841.
- Stage 2 "fewer round trips per write" (tasks 2.0 to 2.4) on `feat/robustness-at-run-time-2`;
  reviewed (MEDIUM set, `accepted=1`: R-18, fixed) and checked (all items met):
  - a generic replace opens one tenant session and reads once before the write (was up to 4
    sessions and 3 reads); a create with a transformer 2 → 1 sessions; a batch 7 → 1;
  - the stored-file class is looked up once at install, not per batch (3 → 0 per batch);
  - `TenantApi` builds its `TransactionApi` once (DD-14);
  - a missing aggregate now answers NotFound before InvalidBody (DD-15, upgrade note written).
- Task 2.4, the close (2026-12-09): rebased on develop; two unit expectations develop recorded
  before the stage landed (the `Session.completed` face, a replace's reads) brought to it;
  CHANGELOG entries under Unreleased; GitNexus `detect_changes` HIGH, all within the plan;
  `make check-all` and `make test-containers` green; PR opened (number with the coordinator).

## Decided since the PLAN

DD-1 to DD-16; findings R-1 to R-28 (design.md, Delivery decisions and the review-findings
sections). Stage 2's findings under the floor (R-19 to R-28) are one todo in `tasks.md` Open
issues.

## Open

- **Acceptance** (stage 2 is the last stage): `evidence/acceptance.md` is prepared; the owner
  decides demo or skip (the lead recommends skip: a technical EPIC). Said so in the PR.
- **The archive** is a later PR, after the acceptance. The full review (P-0005) runs then.
- **`tasks.md` Open issues** keeps the earlier stages' todos (the `tenancy.py` split, the
  1,000-chapter cost, deleting the test-control shims, RISK-8's note to the consumer).

## Next

The acceptance decision, then the archive, once the stage 2 PR has merged.

Notes for that session:

- **Re-indexing:** ask the coordinator session for the slot first.
- **Workspace:** `make install` (`uv sync --all-extras`); a bare `uv sync` drops the extras.

## Prompt

Act as the team lead. With stage 2 of openspec/changes/robustness-at-run-time merged, record the
owner's acceptance decision in evidence/acceptance.md, then archive the change (full review,
P-0005), from handover.md.
