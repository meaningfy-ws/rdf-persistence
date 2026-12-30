# Hand-over: file-hooks, before stage 1

## Done
The EPIC and its PLAN: gated 8.9/10, pass, and every question answered by the owner on 2026-12-29. The plan was read again at `develop` `86202132d` (0.44.0) on 2026-12-30, and what had to go first is in `develop`. No code is written yet.

## Decided since the PLAN
No decision changed. The re-read of 2026-12-30 corrected D-3, D-6 and D-9 and added error row 23 (`evidence/decisions-log.md`, the last three lines).

## Open
none

## Next
Stage 1, task 1.1: add `previous` and `remove` to the record, and give each callback a deep copy. It starts at once, with the merge of this plan.

What the lead needs to know:

- Building and narrow tests go on from the start. No full gate is run and no stage is merged until two other jobs are in `develop`: a set of repairs from another chat, and the move of this repository to skillery 5.6.0, which changes the check scripts. The coordinating chat tells the lead when both are in. The lead then merges `develop` into the stage branch before its full gate.
- One full gate on this repository at a time, `TMPDIR` under `/home/lps/.cache/agent-tmp`, at least 8 GB of memory free. `make check-all` took up to 41 minutes on a busy machine, so a limit of 30 minutes is too short. `make test-containers` too when an adapter changes; this plan changes none.
- An independent review before every merge, and no release.
- Models: Opus for the lead, reviewers and testers; Opus or Sonnet for builders. No Fable.
- Task 2.6 d) proves an answer the owner gave (403 for a filled slot the uploader may not write). If it is not green, stop and ask.

## Prompt
Run the EPIC file-hooks as its lead (`epic-delivery`). Read `AGENTS.md`, `openspec/changes/file-hooks/handover.md`, then `design.md` and `tasks.md` of that folder. Start stage 1 at task 1.1, in a worktree branched from `develop`. The gates and what they wait for are at the end of `tasks.md`.
