# Hand-over: second-store, parked after stage 1

## Done
Stage 1, PR #1208, in `develop`. It stays there.
Merged PRs of this EPIC: #1208.

## Decided since the PLAN
D-9 to D-20, evidence/decisions-log.md, Delivery decisions. D-21 and D-22 are recorded on the branch of the draft PR #1211 only: the owner held the EPIC on 2026-12-23, because stage 2 found service queries that Oxigraph reads differently (an empty `NOT IN ()` removes every solution; a space before the bracket of `CONCAT` or `COALESCE` is refused; `ADD GRAPH` of a missing graph succeeds).
D-23: parked until further notice; GraphDB comes first (owner, 2027-01-02).

## Open
Whether Oxigraph is resumed, and when: the owner's.

## Next
none. The EPIC is parked until the owner resumes it; no session starts a stage.
On resume: check first whether a newer `pyoxigraph` evaluates these queries as Fuseki does (D-22 waits for that). Then read PR #1211 (tasks 2.1 and 2.2 done, the test moves of 2.3 to 2.8), then re-ground design.md and tasks.md on `develop`, which `graphdb-store` will have changed (the shared `store` fixture, the capability descriptor). Before stage 3: do not claim the public name (task 3.1) until the docs state the `COUNT(*)` difference of D-19. Follow-ups: #1203.

## Prompt
none
