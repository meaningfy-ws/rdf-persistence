# Acceptance: faster-tests-and-ci-lanes

**Accepted** by the owner on 2026-12-05, without a demo, with the missed targets kept as open
issues.

No use case of the toolkit's users changed: the change touches the developer checks only (the PR
gate's feature lane in three shards, the durations kept fresh by the nightly). So no demo was owed;
the lead asked for the verdict after task 1.9's two hand-run nightlies.

What the owner had in front of them:

- PR #803 merged on 2026-12-05; its CI green on the last commit (run 47490910722).
- M2 missed: 1.59 on the second nightly against a target of 1.3 or less (baseline 1.76),
  [ci-times.md](ci-times.md). Under D-1 the miss goes to the owner as an open issue
  (`tasks.md` § Open issues), and nothing else changes to meet the target.
- M1 still to be measured once 10 green code-PR runs exist; the owner chose to wait for them before
  the archive.
- The review: the stage pass (L2+L3) and the full review (L1, L2, L3, L4+L5) found nothing Critical;
  the rest is under the floor in D-12 and D-13.
