# Clarity gate of collection-members-route

PLAN = `design.md` + `tasks.md`, with the spec delta and `features/collection_members.feature`.

- run 0, 2026-11-28, 8.8/10, planner's self-score (not a gate run; a fresh reviewer gates next).
  Gaps then: Q-1 to Q-5 provisional (closed: the developer accepted all five as recommended,
  2026-11-28, `inputs/qa.md`); task 1.3 too large (closed: split into handler 1.3, registration
  1.4 and OpenAPI 1.5); the item schema stays untyped (RISK-5, accepted with Q-5).

Accepted gaps (`DEC-` ids): none.

Scenario sign-off: the developer signed off the scenarios of the spec delta and of
`features/collection_members.feature` on 2026-11-28 (relayed by the lead).

- run 1, 2026-11-28, 8.75/10, fail (fresh reviewer). Claims checked against the code at a9907a2f
  (`members`/`_gather`/`_listed`, `Session.heads`/`get_graph`/`page`, `DocumentApi.listing`,
  `list_request`, `rp_api_entrypoints.yaml` imports, `component_roots`, toy schema): all hold.
  Gaps found, all fixed in the PLAN: (1) RISK-1 did not state the per-page cost of reading each
  item's graph (up to `limit` sequential `get_graph` queries, where a listing uses one query);
  (2) the error matrix said a deleted member is never hidden, but `members()` counts a deleted
  member the caller may not read in `hidden_count` (row split, how-to states it); (3) RISK-3 was
  stale: `listing-curie-filter` does not touch `list_request`; the overlap is textual in
  `router.py`, `documents.py`, `test_documents.py` and `tests/integration/api/test_router.py`;
  (4) PD-3 did not say the step-3 session spans steps 3 to 6; (5) PD-5 left a tie between
  unrelated served classes open (first by schema name, tested in 1.2); (6) task 1.1 gave a
  builder `make check-generated`, which runs `make generate` (the lead's).
- run 2, 2026-11-28, 9.2/10, pass (fresh reviewer), reading only the six gaps of run 1: all closed.
