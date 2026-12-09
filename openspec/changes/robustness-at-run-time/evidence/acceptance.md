# Acceptance: robustness-at-run-time (B14)

Prepared by the lead on 2026-12-09, after stage 2, the last build stage. Appetite MEDIUM: the demo
is offered and the developer may skip it (`epic-delivery`, *Acceptance demo*).

## What the EPIC changed for a user of the toolkit

| Stage | Change | How it is verified |
|---|---|---|
| 1 (#831) | A refused store connection is tried again (`max_attempts`); NDJSON streams escape U+2028 and U+2029; a dump and a restore read and write the archive off the event loop; the write costs measured (`evidence/measurements.md`) | unit and feature tests, `make test-containers`, `make test-perf` |
| 3 (#841) | The test-control tools ship as `rdf-persistence-test-control`; the old paths warn for one release | unit tests, the release build of both wheels |
| 2 | A generic write opens one tenant session and reads the aggregate once before writing; a batch plans and commits in one session; the stored-file class is worked out once; a replace of a missing aggregate answers 404 even with an invalid body (DD-15) | `tests/unit/api/test_write_round_trips.py` (sessions and reads counted before and after), the write suites unchanged but three read counts (DD-15), `make check-all`, `make test-containers` |

The EPIC changes no use case: no new route, form or answer, apart from the refusal order of
DD-15. There are no `@manual` scenarios in `tests/manual/` for it.

## The lead's recommendation

Skip the demo: the EPIC is technical, every change is verified by an automated test that counts or
times what it changed, and the answers stay as they were.

## The developer's decision

Skip, accepted without a demo: the owner, 2026-12-09, in the lead's session ("i accept your
recommendations, proceed"), on the recommendation above.
