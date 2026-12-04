# Hand-over: docs-first-hour, after stage 1

## Done
Stage 1 (the first hour), PR #779 (merged by the watch-and-merge command after this note).

## Decided since the PLAN
D-16 to D-22, F-1, F-2 (design.md, Delivery decisions and "Stage 1 review").

## Open
- Toolkit issues #781 (activity classes, D-19) and #782 (`rules` default): when either lands, revisit
  `tutorials/first-api.adoc` steps 2 and 4.
- M1 to M4 are the owner's at acceptance (after stage 4); the lead's `make check-example-release`
  against `v0.28.0` passed on 2026-12-04.
- Under-the-floor findings of stage 1 (design.md) are candidates for B16's tooling pass, not owed.
- Session hygiene: in a fresh worktree run `make install` before `make lint check-quality`; a plain
  `uv run pytest` strips the extras that `check-types` needs, so builders use
  `uv run --all-extras pytest <file>`.
- For B3 (faster-tests-and-ci-lanes): this stage changed `develop/testing.adoc` (the `check-example`
  paragraph near l.111), `.github/workflows/nightly.yaml` (new job `example-release`) and
  `tests/unit/tooling/test_lanes.py` (new T4; the nightly job list and checkout count).
- For B1 (safe-defaults-and-green-nightly): this change's delta MODIFIES "CI runs the static checks
  and the tests in parallel jobs, without containers"; the second to archive rebases its delta.

## Next
Stage 2 (the structure): the stage start of task 0.4 (re-read the inputs/recheck.md rows for the
moves, `make reindex`), then task 2.1. Read first: tasks.md §2, design.md D-6 to D-8 and D-16 (review set),
page-map.md (moves, navigation), features/docs_first_hour_manual.feature @M3.

## Prompt
Act as the team lead (meaningfy-building:team-lead) and deliver stage 2 of the OpenSpec change
`docs-first-hour` in rdf-persistence from openspec/changes/docs-first-hour/handover.md, following
epic-delivery, meaningfy-core:technical-writing and docs/modules/ROOT/pages/develop/agents.adoc.
Remove the stage-1 worktree (`git worktree remove .worktrees/docs-first-hour`), then create
the worktree .worktrees/docs-first-hour on a new branch `docs/docs-first-hour-2` from
origin/develop and work only there. Review set per design.md D-16. Authority as for stage 1:
commit, push, open the stage PR into develop and merge it with `gh pr merge <n> --merge --admin`
only on green CI; no release. Questions to me in one round.
