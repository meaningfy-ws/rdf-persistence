# Seeds of batch-class-reads (secondary; never deleted or groomed)

Captured 2026-11-30 by the planner (a subagent; the owner was not reachable). Code read on
`develop` at `b69e6a228`.

## The owner's brief

Plan one small change, `batch-class-reads`, for issue #594. Planning only. The first task is a
measurement, test-first: count sessions and queries for a batch of N replaces (N e.g. 1, 10, 100;
the batch limit is in the code) on the in-memory store and, if cheap, on Fuseki, with a stated
threshold. Then one decision with options: (a) close as acceptable, keeping the measurement as a
guard; (b) read every stored class in one query up front, leaving the transformer sessions alone;
(c) one session across the whole plan. Estimate each option's blast radius from the code and
recommend from evidence. Build tasks for the recommended option run only when the measurement
exceeds the threshold; under it, the change closes #594 with the guard test only. Appetite TINY or
SMALL, one stage, one PR. Name the files this change touches and whether they overlap with
`toy-service-without-workarounds`, which may be built in parallel.

## Issue #594 (open, no comments)

"Plan a batch's replace class reads in one session. Left open by family-filters-follow-ups (task
2.4b, from #587, F-S21): a batch of N replaces on a route with descendants opens N short planning
sessions to read each aggregate's stored class. One session would need `_plan` to stop opening the
transformer's session per operation, or would nest sessions and hold one across every operation's
validation. A design question: decide whether the N reads matter before changing it."

## Sources read

- `openspec/changes/archive/2026-11-30-family-filters-follow-ups/` `proposal.md`, `tasks.md`
  (task 2.4b). That change has no `design.md` and no `handover.md`.
- `openspec/changes/archive/2026-11-30-generic-write-contract/design.md` (PD-7 step 4, the
  transformer's own session; the accepted "planning session per transformed batch operation").
- `rdf_persistence/api/services/aggregates.py` (`_replace_class` l.80-102, `_transformed`
  l.108-152, `write_all` l.314-361, `_plan` l.363-397, `_apply` l.399-421).
- `rdf_persistence/api/entrypoints/router.py` (`TenantApi.transactions` l.466-511, `_plan`
  l.513-548, `DocumentApi._version_of` l.353-361).
- `rdf_persistence/persistence/services/session.py` (`open_session` l.2127-2188, `get_graph`
  l.803-820, `READ_GRAPH` l.151, `root_values` l.850).
- `rdf_persistence/tenancy/services/tenancy.py` (`tenant_session`, `_routed_session`,
  `store_name_of` with its cache).
- `tests/unit/api/test_subclass_under_parent_path.py` (T8, l.272-293), `tests/unit/api/subclass_issue.py`
  (`stored_graph_reads`, `Issue.batch`), `tests/perf/store/` (Fuseki budgets),
  `tests/integration/api/conftest.py` (`ToyService` over Fuseki).
- `openspec/changes/toy-service-without-workarounds/tasks.md` on `develop` and on
  `origin/docs/toy-service-rescope` (the files it touches).
