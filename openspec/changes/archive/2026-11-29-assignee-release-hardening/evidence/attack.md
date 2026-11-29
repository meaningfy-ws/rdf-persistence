# Attack on the PLAN of assignee-release-hardening (planner, 2026-11-28)

Each counterexample: the input, state or order of events under which the PLAN fails, and where it
went.

| # | Counterexample | Outcome |
|---|---|---|
| A1 | The release runs on a `deleting` tenant: `AccessRules.require` refuses every caller of a tenant that is not active (`access.py` l.265), so every assignee would be "unreadable" and stripped | PLAN fix: D-2 step 1 returns at once; error-matrix row; T6 |
| A2 | A `grant_roles` start-up while one tenant's migration failed: its session raises `TenantBehind` | PLAN fix: D-3 skips `behind`; error-matrix row; RISK-3 covers its later release |
| A3 | The start-up crashes after `migrate_shared`, before the release: the next start-up sees no pending migration and never releases | RISK-3, accepted (the next grants change finishes it) |
| A4 | Reusing the scan's graph with a version read after it: a write between the two is overwritten (lost update) | DEC-7 no-go; anti-pattern row |
| A5 | `FakeStore.on("update", Conflict)` may not surface as the session's `Conflict` (the commit may translate store errors) | PLAN fix: T2 makes a real conflict with an `after_read` hook |
| A6 | A token-role assignee cannot be made by `assign` in the toy world (no edge role in a token) | PLAN fix: T5 seeds with `_allow_assignees`, named as an exception in the anti-pattern row |
| A7 | `exc_info=True` on the per-root record would put a validator's text (tenant values) in logs | DEC-5: `error.type` only; abort at the boundary keeps `exc_info` |
| A8 | Two grants changes in a row run two releases on the same root concurrently | error-matrix row: the second conflicts, re-reads, finds nothing |
| A9 | A consumer keeps calling `Tenancy.set_grants` (the first consumer does today) | RISK-1; docs; the consumer's protocol takes the kit unchanged |
| A10 | Removing `Collaboration.release_unreadable` breaks a consumer | Grep of the consumer repository: no caller; CHANGELOG BREAKING |
| A11 | The listing reusing `is_absolute_iri` loosens a check (Unicode spaces) | Recorded in What Changes; T14 pins both sides; RFC 3987 allows them |
| A12 | Dropping the `PLR0913` file waivers fails `make lint` on a constructor the PLAN did not name | D-8: line-level `noqa` with a reason on constructors and the port only; task 1.2 accepts on `make lint` |

**The assumption which, if false, sinks the PLAN:** that `AccessRules.may` given the whole access
record answers for one principal what it answers given that principal's own record
(`workflow-assignees` D-4, "`may` keeps only the rules naming the principal it is given"). If it
were false, the release would keep or drop the wrong assignees on every path this change adds.
It holds today (`access.py` l.311, l.359, l.378, l.402 filter on `caller.principal`); the existing
T14 cases "access kept by an aggregate grant" and "a prohibition takes the reading" exercise it.
