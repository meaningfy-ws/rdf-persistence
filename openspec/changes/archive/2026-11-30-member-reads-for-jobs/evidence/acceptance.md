# Acceptance: member-reads-for-jobs

**Skipped**, 2026-11-30, by the owner. The demo (a job reading a collection's members as a member,
the feature scenarios of `features/member_reads_for_jobs.feature`) was offered at hand-over; the
owner asked to merge and proceed without it. SMALL appetite: the demo may be skipped.

What stands in for it: the five signed-off scenarios pass end to end in
`tests/feature/test_member_reads_for_jobs.py` (no stub of the toolkit); `make check-all` green
after the fix pass on `55e18e35`; `make test-changed check-quality` green on the last rebase
(`cd3c6ddc`) and `make check-quality` on the merged head (`f18d05ea`). PR #547 was merged at the
owner's word without waiting for its CI run on that head.
