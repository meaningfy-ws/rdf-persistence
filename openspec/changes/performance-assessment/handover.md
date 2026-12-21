# Hand-over: performance-assessment, after stage 1

Written 2026-12-21 by the lead. The PLAN is accepted by the owner at 8.9/10
(`evidence/clarity-gate.md`, *Owner acceptance*). Stage 1 is the only stage.

## Done

- **Stage 1** (tasks 1.1 to 1.11, PR #1142): four perf files
  `tests/perf/store/test_profile_{write,listing,referrers,events}.py` and `profile_support.py`; no
  production file and no budget file changed.
- **Profile** (`evidence/profile.md`): loaded-machine figures. Ranked: #963 `not_held_by` page
  (4.6 s at 10,000), #963 `held_by` page (1.7 s), #971 stream (1.9 s; first bad commit
  `25291d760`); #125 probes h4 and h5 fail (unranked). The five issue comments are posted, their
  links in `evidence/profile.md` *Owner approval and links*.
- **Gates:** local `make check-all` PASS on `3b4a5a48a` (13600 passed). Review `critical=0
  warning=4 note=3`, all under the floor; checker `pass`.
- **Acceptance report:** `evidence/acceptance-report.md`, in the close PR
  `docs: performance-assessment acceptance report` (not merged; the owner answers first).

## Decided since the PLAN

D-9 (helpers copied into `profile_support.py`, not imported from test modules) and D-10 (review and
checker), both in `evidence/decisions-log.md`. The owner chose "measure anyway, figures marked
loaded" on 2026-12-21; Q-7 ran on its recommendation (a), the 512 MB Fuseki heap.

## Open

none

## Next

Accept performance-assessment by the owner (`accept performance-assessment` on the close PR), then
archive. On accept the lead adds `evidence/acceptance.md`, merges the close PR after the local gates,
writes `evidence/docs-owed.md` ("no docs owed": no use case, architecture or user-facing behaviour
changed), archives the change per `spec-stewardship` and runs the close-out.

## Prompt

Act as the team lead (epic-delivery); read docs/modules/ROOT/pages/develop/agents.adoc. Close
openspec/changes/performance-assessment from handover.md: on the owner's `accept
performance-assessment`, add evidence/acceptance.md, merge the close PR after the local gates, then
archive the change and run the close-out. On `reject performance-assessment: <text>`, log it in
evidence/decisions-log.md and plan a fix stage.
