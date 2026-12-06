# Hand-over: search, after stage 1

## Done
Stage 1 (tasks 0.3, 1.1 to 1.4: the `rp_search` mark, `Catalogue.search`, the query, the
conformance suite, the `Searches` service), PR #904 (merged after this note on the green local
gates, P-0021).

## Decided since the PLAN
DD-2 to DD-7 (design.md, Delivery decisions).

## Open
- B6 (`split-the-api-kit`) goes first in merge order by the owner's priority (2026-12-06, "Prioritise
  b7 ASAP"). Stage 2 edits `kit.py`, `router.py`, `openapi.py`: if B6 stage 2 has merged,
  `ServiceKit.search` and `searches` go into its `kit_lookup.py` beside lookup, and the route
  beside lookup's wherever B6 put it (DD-1); re-read their homes before the 2.1 brief (task 0.3's
  way, RISK-4).
- B7 (`typed-ts-client` DD-8) adds `PagePosition` (total, limit, offset, next_cursor) with `Page`
  is_a it, and builds listing pages in OpenAPI as `allOf: [PagePosition]` plus items (`openapi.py`
  `_page_of`, `catalogue_openapi.py` `summary_page_schema`). `SearchPage` is not a `Page` (no
  total, DEC-10): when task 2.1 writes its 200 schema, follow whatever B7 has merged by then, and
  keep `SearchPage` free of `total`.
- Lessons for stage 2's briefs: the builders' narrow checks missed repository-wide guards (module
  size, shape snapshot, layout rows, served goldens, PD-1) twice (DD-5); say in each brief which
  of these the task can trip, and that a new test needs `make scenario-map` before its report.
- Follow-ups in tasks.md *Open issues*: the marker re-map of three input-rule tests (task 2.1,
  DD-7 F-1.3); the shared rows builder and public `labels_key` once B6 moves lookup (F-1.5, F-1.6).
- `tests/integration/store/test_activity_cost.py` timed out once (120 s) under a load average of
  25 on 20 cores after the machine's memory stall (2026-12-06); green alone and in two earlier
  runs. Watch it in stage 2's `make test-containers`; quarantine per the testing checklist if it
  recurs on an idle machine.
- GitNexus: each worktree has its own index; pass the worktree path as `repo` to `impact` and
  `detect_changes` (the name `rdf-persistence` answers from the main checkout's stale index).
  `detect_changes` labels the stage "critical" from a name match on `__init__`; read
  `changed_symbols`, not the label.

## Next
Stage 2, task 2.1. Read first: tasks.md §2 and its preamble, design.md D-6, D-8 and DD-1, DD-7,
specs/rp-service-api/spec.md, specs/rp-catalogue/spec.md ("another tenant's book", "Search meets
its budget").

## Prompt
Act as the team lead. Deliver stage 2 of openspec/changes/search from handover.md.
