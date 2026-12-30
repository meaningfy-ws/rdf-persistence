# Decisions log of nightly-time-limits

## Delivery decisions

2026-12-30 · DEC-1, DEC-2 · `openspec/specs/rp-developer-checks/spec.md`: the requirement "A test cannot hang the checks" gets longer limits for the nightly shards and for a test in the nightly feature lane, and one new scenario; its other scenarios do not change · approved by the coordinator of release 0.44.0, on the measured times in `proposal.md`

2026-12-30 · DEC-3 · `openspec/specs/rp-developer-checks/spec.md`: the same requirement names a second kind of test that may carry a timeout mark without being `slow`, one that traces every allocation; its scenarios do not change · approved by the coordinator of release 0.44.0, after the nightly 52798350524 stopped that test at 120 s
