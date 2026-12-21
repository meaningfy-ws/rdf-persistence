<!-- SECONDARY INPUT: what the shaping session read in the code, 2026-12-18. Not groomed. -->

# Code facts for performance-assessment

Read on the checkout of branch `docs/shape-epic-candidates`. Nothing was run.

## What already measures

- `make test-perf` runs `tests/perf` with marker `perf`; it is not part of `make check-all`
  (Makefile target comment). Files: `tests/perf/test_write_costs.py` (SHACL share and two lock waits,
  the decision rules of the archived `robustness-at-run-time` DEC-4, on the toy service over the fake
  store), `test_session_performance.py` (replace and remove, `BUDGET_SECONDS = 2.0`),
  `test_fakes_performance.py` (a splitter, `BUDGET_SECONDS = 1`), and `tests/perf/store/`
  (`test_store_budgets.py`, `test_catalogue_budgets.py`, `test_batch_class_reads_cost.py`,
  `test_dependents_cost.py`, `catalogue_fixture.py`) on a real Fuseki.
- `test_catalogue_budgets.py`: `PAGE_MEDIAN_MS = 300` (catalogue-port DEC-9), `STREAM_MEDIAN_MS = 1045`
  (the spike's median of 871 ms times 1.2; DEC-9 itself asks 1,000 ms), `LOOKUP_MEDIAN_MS` 225 (1.5
  times a first median of 150 ms), `SEARCH_MEDIAN_MS` 142.5 (1.5 times 95 ms). A test asserts the
  median and only records the 95th percentile, because the machine is shared (Q-21 there).
- `archive/2026-12-09-robustness-at-run-time/evidence/measurements.md`: three runs on the toy service
  over the fake store. SHACL share of a write: 0.108 (1 chapter), 0.141 (10), 0.087 (100), 0.007
  (1,000). `median_request_s`: 0.11, 0.16, 1.39 (100), 117.27 (1,000). Locks: `SPARQL_PARSER_LOCK`
  share 0.000, `_PYLD` 0.013. Eight concurrent writers take about as long as eight serial ones
  (CPU-bound in one process). Its DEC-4: measure first; a follow-up for any figure past its rule.
  No rule was past; the 1,000-chapter figure was "seen beside the rules".
- `docs/.../develop/testing.adoc` names `tests/perf/` as the folder of the wall-clock budgets run by
  `make test-perf`.
- #963 reports, from `listing-queries` stage 2 (TC-13, Fuseki, 1,000 members, 50 per page): median
  0.076 s per page held, 0.137 s excluded. Nothing above 1,000 was measured.

## Where each issue's code is now

- #1052: the generic `POST` (`rdf_persistence/api/entrypoints/aggregate_routes.py`, the write
  through `rdf_persistence/api/services/aggregates.py`, the commit in
  `rdf_persistence/persistence/services/`). No file moved that the issue names. The figure was taken
  on the fake store, so the cause may be the fake's own parsing.
- #971: `tests/perf/store/test_catalogue_budgets.py::test_the_stream_of_all_1226_has_a_median_within_the_budget`
  exists, budget unchanged at 1,045 ms. The issue's own "to do" is a run on an idle machine at the
  current `develop`, then a bisect; the issue's runs were 1,346 and 1,224 ms.
- #963: `held_plan` and `_members` in `rdf_persistence/api/entrypoints/listing_membership.py`. The
  members come from `Collaboration.members` (`rdf_persistence/collaboration/services/`); the list
  is returned whole (`list(listed.member_iris or [])`), no cap. The held plan is the server's
  `held_by` and `not_held_by` listing filters (`rp-service-api` spec). A cap exists elsewhere
  only for a cascade (`max_roots`, `reference_collections.py`), a different limit. Still true.
- #252: the three items still hold. The generic `DELETE` in
  `rdf_persistence/api/entrypoints/document_api.py` (`remove`) opens
  `self._kit.collaboration(checked)` for every non-cascade delete, to pass
  `collaboration.readable_referrers`. The referrers read is `Collaboration.referrers` /
  `readable_referrers` in `rdf_persistence/collaboration/services/collaboration.py`, the SPARQL in
  `rdf_persistence/persistence/services/referrers.py`. The diagnosis of a refused cascade is in
  `Collaboration` (the `InUse` path); the PLAN reads it to confirm the "all rows of every root" cost.
- #125: `rdf_persistence/events/services/relay.py` (`Relay`, `wake`, `run_once`, `_drain`,
  `_publish`), `rdf_persistence/persistence/services/outbox.py` (`READ_PENDING`),
  `rdf_persistence/events/services/event_stream.py` (resume by `Last-Event-ID`, `relayed_since`),
  `rdf_persistence/events/services/event_hub.py` (bounded queues, `offer` never waits), the route in
  `rdf_persistence/api/entrypoints/sse.py`. The timing knobs are in `rp_api_settings.yaml`
  (`resume_window_seconds` default 604,800) and `rp_events_settings.yaml`. No setting caps the
  open streams (h3 holds by search: no such name). h4, h5 and i3 not checked by running.

## Owned elsewhere

- `file-routes-per-class` owns #947 and #1053 (task 3.4). `second-store` takes #1051. Neither is
  touched here.
