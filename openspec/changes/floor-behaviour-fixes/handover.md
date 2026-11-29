# Hand-over: floor-behaviour-fixes, after stage 2

## Done
Stage 1 (tasks 1.1 to 1.7), PR #511, merged. Stage 2 (tasks 2.1 to 2.7 and 2.8's gates, review
and check), PR #519 (merged by the lead after this note).

## Decided since the PLAN
D-1 to D-8 (design.md, Delivery decisions); the stage-1 review's F1 and F6 and the full review's
G1 accepted and fixed; every other finding listed under the floor. The checker's two notes were
lead-fixed. #271: not reproduced in 200 runs; H1 confirmed and fixed in the test (D-8 closes it).

## Open
- For the developer: `GuardContext` impact HIGH and stage 2's `detect_changes` CRITICAL (the
  write path, where PD-12 puts the absence guard); stage 1's `detect_changes` CRITICAL (flow count
  only); #271 closed against the PLAN's "leave open" (D-8); D-1 to D-8 to validate.
- Follow-up #517 (L1-2): `_require_nested_alike` does not `rely_on` the nested heads it reads.
- Owed doc F2: `architecture/generation.adoc` does not show E-2's new failure text.

## Next
Acceptance demo skipped by the developer (`evidence/acceptance.md`); `evidence/docs-owed.md`
written, both committed. Gates on the head rebased on origin/develop `c42034ba` (with #520):
`make check-all` exit 0 (quality 29/29; unit 10007 passed, 1 xfailed; feature 207 passed;
generator 2394 passed, 1 xfailed); `make test-containers` exit 0 (394 passed). An earlier run
beside another lane failed `test_sparql.py`'s "too long for the parser" (order-dependent, outside
this change) and timed out TC-50; both pass alone (PR #519's gate report). 2.8's close: the proposal reconciled (P-0004), the archive with the specs synced, row 27 of
`openspec/changes/README.md` set to "delivered", one docs PR; the comments on #235, #214, #271
(#252, #189, #192 and #459 are done).

## Prompt
Act as the team lead. Close floor-behaviour-fixes from handover.md, in
`.worktrees/floor-behaviour-fixes-s2`: read `temp/containers-s2d.log` (re-run `make
test-containers` once in the background only if it is incomplete; re-run the full gates only if
origin/develop moved past `212f5f03`), replace PR #519's "running" gate line with the report,
commit this note last, push and merge; then the archive and its docs PR, the comments on #235,
#214 and #271 (drafts listed in the session prompt), and D-1 to D-8 with the open points for the
developer.
