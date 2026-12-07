# Hand-over: listing-queries, after stage 1

## Done

Stage 1 is the PR of `feat/listing-queries-1`, merged after this note. It covers tasks 0.1 and
1.1 to 1.5 (#879, #881).

- **What stage 1 ships:**
  - a repeated equality filter on an HTTP listing matches any of its values, at most 50 distinct
    values per parameter (DEC-1, DEC-2). The repeats are grouped in `http_list_request` (D-6), held
    in their own plan slot `ListPlan.any_of`, rendered by `any_of_patterns.py` and joined in
    `plan_terms` by addition only (D-7). `Session.find` with a list still needs every value;
  - every listing (full, summary, stream, by cursor) sorts by `created`, `-created`, `modified`
    and `-modified`, read on the graph's stamps; `modified` falls back to `created` (DEC-3, D-4);
  - a summary listing shows the stamps when `fields` names them (DEC-4);
  - the OpenAPI declares equality filters repeatable, the four sort keys and the two date-time
    summary properties; the typed TypeScript client takes filters as arrays (BREAKING);
  - keyset cursors given before the upgrade stay valid: each new plan key enters the fingerprint
    only when set;
  - `typed_value` moved from `listing.py` to `typed_values.py` (size ceiling, D-5).
- **Gate:** `make check-all` on `b663415fe`, rebased onto `develop` `985a5ef98`: quality,
  check-map, examples, client 8, generator 2949, feature 460 passed; unit 12507 passed, 3 failed.
  Two were older `test_openapi.py` tests still expecting a single-valued filter and no stamps in a
  summary schema, fixed in `ce47cd34e` and re-run green alone. The third,
  `test_lanes.py::test_check_all_stops_a_lane_after_five_failures…`, passes run alone (fails only
  under load; this branch touches neither it nor the Makefile). `make test-containers` 462 passed
  in 575 s. `openspec validate listing-queries --strict` valid. `make check-map
  CHANGE=listing-queries` fails only on the 8 stage-2 held-by scenarios.
- **GitNexus:** the impact at 0.1 found `list_request` CRITICAL and `condition_patterns`,
  `plan_terms` HIGH; it went to the owner, who chose a re-plan (D-6, D-7). Neither CRITICAL nor
  HIGH symbol was edited except `plan_terms`, by addition (the query-text golden
  `term_models_sparql.json` is unchanged). `detect_changes` against `develop` `985a5ef98` rated
  the stage CRITICAL: 158 symbols, 28 affected flows, all of them the listing and OpenAPI flows
  this stage changes on purpose.
- **Review:** one L2+L3 pass (MEDIUM, P-0005): 9 findings, 7 accepted and fixed, among them F1
  (Critical: the scope guard did not read `any_of`, so a protected slot could be filtered by a
  repeat). F8 is under the floor.
- **Checker:** 4 items, all met (briefs, decisions and findings, stage-1 scenarios, docs);
  `make check-docs` passed.

## Decided in stage 1

- D-4: `ListingTerms.p_sort` became `sort_value`, built by `plan_terms` for a slot or a stamp.
- D-5, D-7: `typed_value` moved out of `listing.py`; any-of in its own plan slot.
- D-6: repeats grouped in `http_list_request`, not `list_request`.
- The lead's delivery decisions and the accepted findings F1 to F9.

All are in design.md: "Anchors re-read at 0.1", D-4 to D-7, "Delivery decisions (stage 1)",
"Stage 1 review (L2+L3, one pass), accepted findings".

## What stage 2 needs to know

- `listing.py` sits at its size ceiling, 334 lines in `CEILINGS`, and may not grow; task 2.2 adds
  to `Listings.plan`. Make room first (the F8 follow-up moves `split_any_of` and the hop loop;
  tasks.md "Open issues").
- `plan_terms` now joins `_condition_parts` and `any_of_patterns`; the held-by patterns join the
  same way, by addition, so the query-text golden stays unchanged.
- The fingerprint rule: `held_iris`, `excluded_iris` and `held_deep` enter `cursor.fingerprint`
  only when set, as `any_of`, `sort_on_graph` and `summary_stamps` do.
- The scope guard (`scope_guard._asked_predicates`) reads `conditions` and `any_of`; a new plan
  slot that names predicates must be read there too (F1).
- `make check-map CHANGE=listing-queries` fails until stage 2 names its 8 held-by scenarios
  ("A listing filters by the collections that hold its aggregates").
- The 1.4 route tests order by the real clock (no clock seam on the routes); a follow-up if one
  ever flakes.
- 2.0 says `make reindex`; `make reindex-graph` suffices unless the session wants search by
  meaning. In a worktree, GitNexus indexes under the worktree's path: pass it as `repo`.
- TC-13's membership part and RISK-1's timing (about 1,000 members, the time per page in the PR)
  belong to 2.4.

## Next

Stage 2 (#771): tasks 2.0 to 2.4, branch `feat/listing-queries-2` from `develop` after this
PR merges.

## Prompt

Deliver listing-queries stage 2 (held by a collection, #771) with epic-delivery: start from
openspec/changes/listing-queries/handover.md and tasks.md § 2; stage 1 is merged.
