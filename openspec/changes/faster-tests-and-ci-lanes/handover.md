# Hand-over: faster-tests-and-ci-lanes after stage 1

Written 2026-12-05 by the lead, as the last commit of PR #803 (stage 1). Stage 2 was struck by the go
rule, so this is the change's only build stage. What remains is the close: task 1.9, the acceptance
verdict and the archive.

## State

- **Merged with this PR:**
  - tasks 0.2 and 1.1 to 1.8;
  - the decisions D-9 to D-13 in `design.md`;
  - the evidence in `evidence/baseline.md`;
  - the audit report `tests/audit/report-2026-12-05.md`;
  - the refreshed `.test_durations`, 14,182 ids.
- **Struck:** tasks 2.1 to 2.4. `E / T` was 0.047, below 0.10. The shared-service requirement is out of
  `specs/rp-developer-checks/spec.md`.
- **Signed off:** the scenarios (Q-B3-4, `inputs/qa.md` round 2).
- **The review is done:** the stage pass (L2+L3) and the full review (L1, L2, L3, L4+L5) found
  nothing Critical. Their remaining findings sit under the floor in D-12 and D-13. L4-W1, the floor
  job being skipped rather than failed when a shard fails, is the one Warning left; the owner is told
  in the report.

## Next session: start here

1. **Task 1.9, after merge.** Write the results into `evidence/ci-times.md`.
   - Run the nightly by hand on `develop` twice: `gh workflow run nightly.yaml --ref develop`, the
     second after the first ends. The first saves the CI durations; the second splits on them. Read
     M2 on the second: the slowest unit shard's pytest time divided by the fastest's, target 1.3 or
     less, baseline 1.76.
   - M1: the median wall time of the first 10 green `ci.yaml` runs of PRs that change code, target
     7.0 min or less. The command is in `tasks.md` 1.9.
   - Record both scenarios of `tests/manual/faster_tests_and_ci_lanes.feature`: pass or fail, the
     date and the run ids. A miss goes to the owner as an open issue, with the per-shard times;
     nothing else changes to meet a target (D-1).
   - The schedule reads `main`'s `nightly.yaml` until the next release, so only hand-run nightlies
     use the new jobs until then.
2. **The acceptance verdict.** No use case of the toolkit's users changed: this change touches the
   developer checks only. So no demo is owed; ask the owner for the verdict and record it in
   `evidence/acceptance.md`. Also record `evidence/docs-owed.md`: none beyond the durations rows that
   1.9 fills in `develop/index.adoc`.
3. **The archive, in its own PR.** Run `openspec archive faster-tests-and-ci-lanes --yes`, then
   `make fix-spec-links`. Add rows for B1 (`safe-defaults-and-green-nightly`: delivered #789 and
   #793, archived #794, released 0.29.0) and B3 (this change) to the review-backlog table in
   `openspec/changes/README.md`. No release.

## Watch for

- **The no-test-lost count of task 1.3 holds.** On PR #803's CI run 47489387560, the three feature
  shards ran 128, 127 and 126 tests: 381 in all. The lane collects 381 on the same commit, and
  `evidence/baseline.md` records it. That run's floor job failed for another reason: `coverage xml`
  applied the config's 80 % to a union at 77 %. It was fixed in the commit before this note; the
  floor job ran only in CI, never in `make check-all`.
- **The worktree `.worktrees/b3-baseline`** (detached at `9e2de5aa6`) holds the raw baseline runs
  under `temp/b3/`. Remove it once the archive is merged.
- **Open issues the baseline made live:** the feature lane's set-up share is 34 %, above the 15 % of
  the open issue *Feature-tier fixtures*. That issue is now the owner's to schedule.
- **Overlaps:** `module-size-and-layers` stage 3 edits `pyproject.toml` and moves the Redis adapter.
  `docs-first-hour` stage 4 edits `CHANGELOG.md` and pages outside `develop/`. Whichever merges second
  rebases and runs `make check-architecture` and `make check-docs`.
