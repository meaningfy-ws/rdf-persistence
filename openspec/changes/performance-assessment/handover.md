# Hand-over: performance-assessment, after stage 1

Written 2026-12-21 by the lead. The PLAN is accepted by the owner at 8.9/10
(`evidence/clarity-gate.md`, *Owner acceptance*). Stage 1 is the only stage.

## Done

- **Stage 1** (tasks 1.1 to 1.9 and 1.11, PR #1142, branch `feat/performance-assessment-1`): four
  perf files `tests/perf/store/test_profile_{write,listing,referrers,events}.py` and
  `profile_support.py`; no production file and no budget file changed. D-9 (helpers copied, not
  imported from test modules), D-10 (review and checker).
- **Profile** (`evidence/profile.md`): loaded-machine figures, as the owner chose on 2026-12-21
  ("Measure anyway, figures marked loaded"). Ranked: #963 `not_held_by` page (4.6 s at 10,000), #963
  `held_by` page (1.7 s), #971 stream (1.9 s; first bad commit `25291d760`); #125 probes h4 and h5
  fail (unranked). R and E2 sit near the superlinear line and could be findings on a quiet machine.
- **Gates:** local `make check-all` PASS on `3b4a5a48a` (13600 passed). Review `critical=0 warning=4
  note=3`, all under the floor (D-10); checker `pass`.

## Open

none

## Next

The close of `performance-assessment`: the acceptance report. Task 1.10's tail is on the owner and
is not a stage: the owner approves the issue drafts in `evidence/profile.md` *Issue drafts*
(bot item 152), then the lead opens each issue or comment and records the links in *Owner approval
and links*. The EPIC cannot be accepted until the links are recorded or the owner declines the
drafts.
