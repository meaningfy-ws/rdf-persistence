# Hand-over: search, after stage 2

## Done
Stage 1 (tasks 0.3, 1.1 to 1.4), PR #904, merged. Stage 2 (tasks 2.1 to 2.3; task 2.4's rows, CHANGELOG
entry, review set and measurement) on `feat/search-2`, ten commits on `develop` at `22de20d9a` (after B8, #965):

- Search is served over REST (`rp-search`, in `api/entrypoints/search_routes.py`) and the kit
  (`ServiceKit.search`, `KitLookup.search`), in the homes B6 and B7 left (DD-8 to DD-10).
- Lookup's and search's routes are registered together by the new `catalogue_assembly.py`, which
  keeps `route_assembly.py` under the 300-line limit (299). `search_routes.py` could not host it:
  `catalogue_openapi.py` imports it, so importing `TenantOpenApi` there closes a cycle (DD-13).
- The rebase on `develop` had mechanical conflicts only. Search shares neither listing-queries'
  `plan_terms` nor the listing request (DD-13).
- Docs: the "Search by words" section, the route row, the `rp_search` mark row, the question.
- Three review todos fixed in stage 2: ASCII digits only for `limit` and `offset`, the OpenAPI
  descriptions from `MAX_WORDS` and `SEARCH_WINDOW`, a query-layer case for the language (DD-12).

## Measured
- Perf guard: median 95.0 ms on the 1,226 fixture (`SEARCH_FIRST_MEDIAN_MS`), so the guard allows
  142.5 ms.
- Probe: the worst search row is 578 ms at 12,260. No row is over 1,000 ms, so no text-index EPIC
  (DEC-12). F-P1A-019 is measured and within budget; its todo stays open for the guard's trigger.
- Details: [evidence/search-timing.md](evidence/search-timing.md).
- GitNexus `detect_changes`: HIGH, every flagged flow inside the plan (P-0064).

## Decided since the PLAN
DD-2 to DD-13 ([design.md, Delivery decisions](design.md#delivery-decisions)).

## Open
none

## Next
Notes carried into the next item, none a blocker:

- Issue #880 stays open. It asks for a listing filter over slots the caller names, with a total.
  Search has no total (DEC-10), and listing-queries left it out (its DEC-9). This change does not
  cover it.
- The todos in [tasks.md, Open issues](tasks.md#open-issues): the text-index EPIC on the guard's
  trigger, vector search, an MCP `search` tool, search of owned parts, case folding (RISK-2), the
  shared rows builder with `labels_key`, lookup's ASCII-digits check, `minimum_cardinality: 1` on
  `SearchPlan.search_words`. The archive step decides where each goes.
- Not search's, seen in the perf lane: `tests/perf/test_write_costs.py` errors on
  `documents.validate_warm` (moved by B6; develop's, the coordinator files it). The stream-of-1226
  budget failed once at 1,224 ms against 1,045 ms under a load average of 16; not search's code.

The next item:
Task 2.4 closes when the stage 2 PR (`feat: serve search by words over REST and the kit`) merges.
Then task 3.1: `openspec validate search --strict`, then `spec-stewardship` syncs the deltas of
`specs/` (`rp-catalogue`, `rp-metamodel`, `rp-service-api`) into `openspec/specs/` and archives
the change.

## Prompt
Act as the lead. Once stage 2 of openspec/changes/search has merged, tick task 2.4 and run task
3.1 from handover.md: sync the spec deltas and archive the change with spec-stewardship.
