> Derives from: EPIC `listing-queries` (proposal.md), issues #771, #879, #881. Decisions: DEC-1 to DEC-10 (proposal.md), D-1 to D-3 and RISK-1 to RISK-4 (design.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` and `make lint`; task gate `make lint check-quality` in the
background (P-0049); commit body `Refs: listing-queries <task> <D-n>`. Builders never commit,
never run `make generate`, `uv sync`, `make test`, `make test-fast`, `make test-changed`,
`make check-all`, `make test-seed` or `pytest --testmon`, never wait with `tail --pid`,
`tail -f … | grep -m1` or `timeout`, and stop a process by its PID only. Each builder brief pastes
the guards of `AGENTS.md` word for word. Two stages, one PR each.

**`rp-manifest.json` inputs.** `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`
(an input of the `persistence/services` and `api/entrypoints` manifests) and
`rdf_persistence/persistence/services/list_parameters.py` (in `library_interface.READING`) stop
every pytest session until `make generate` runs. The lead edits them alone, in the stage's
worktree (tasks 1.1 and 2.1), runs `make generate` and the refresh targets, and commits before any
builder starts. No other task edits a manifest input.

**Scenario map.** Each new test gets its row in `tests/audit/scenario-map.csv` (through its `spec`
marker); each ADDED or MODIFIED scenario is named by a test. Builders list their test ids; the
lead checks `make check-map` at each close.

## 0. Before stage 1

- [x] 0.1 Stage start (lead; DEC-8, RISK-2). Confirm B7 (`typed-ts-client`) stage 2b, task 2.6
  included, is merged into `develop`. Branch `feat/listing-queries-1` from `develop`; re-read the
  anchors of design.md § Context and D-1 to D-3 (`DocumentApi.listing`, `list_parameters.py`,
  `cursor.fingerprint`, the templates of `listing_query.py` and `sparql_catalogue.py`) and amend
  design.md where 2.6 moved them, before any brief. `make reindex-graph` (after the coordinator grants
  the slot); GitNexus impact on `list_request`, `Listings.plan`, `condition_patterns`,
  `plan_terms`, `fingerprint`, `checked_fields`, `items_of` (HIGH or CRITICAL → the owner).
  Accept: the amended anchors are committed; the impact results are in the stage PR.

## 1. Stage 1: any of several values, and the stamps (#879, #881)

Wave A: 1.1 (lead, alone). Wave B: 1.2. Wave C: 1.3 (it shares `listing.py`, `list_request.py`
and `cursor.py` with 1.2). Wave D: 1.4. Wave E: 1.5.

- [x] 1.1 The models (lead; [D-1](design.md#d-1-any-of-several-values-dec-1-dec-2),
  [D-2](design.md#d-2-the-stamps-as-sort-keys-and-fields-dec-3-dec-4)). In
  `rp_persistence_services.yaml`: `filter_any_of` on `Filter`, `condition_any_of` on `Condition`,
  `plan_sort_on_graph`, `plan_summary_stamps` and `plan_any_of` (D-7) on `ListPlan`. In `list_request.py`: the
  constants `MAX_VALUES = 50` and `STAMPS`; in `list_parameters.py`: `MAX_IRIS = MAX_VALUES`
  (an alias, D-1). In `rp_schema_templates.yaml`: `ListingTerms.p_sort` → `sort_value`, and
  `vocabulary.listing_terms` takes it (design § Anchors, D-4). `make generate`, the refresh
  targets. Test first: a `Condition` dumps without `any_of` when none is set; `MAX_IRIS == 50`;
  `listing_terms` carries `sort_value`. Accept: they pass; the regenerated diff adds exactly those
  five slots and the one renamed term.
- [x] 1.2 Any of several values (services; D-1, D-6, D-7, DEC-1, DEC-2; owner re-plan
  2026-12-07). First the move of D-5 as D-7 amends it (`typed_value` → `typed_values.py`, bodies
  unchanged). Files: `list_parameters.py` (`http_list_request` groups; a manifest input: `make
  generate` in the stage worktree), `listing.py` (`_filtered`, `plan`), `any_of_patterns.py` (new),
  `listing_query.py` (`plan_terms` joins it, by addition only), `cursor.py` (`fingerprint`).
  Untouched: `list_request`, `page_request`, `condition_patterns`, `condition_pairs`,
  `commit_state`, `aggregate_reads`. Test first: TC-1 (in `http_list_request`), TC-2 (on
  `any_of_patterns`; no `condition_pairs` case), TC-8 (`any_of` part). Accept: they pass; TC-4
  passes unchanged; `term_models_sparql.json` unchanged.
- [x] 1.3 Stamps as sort keys (services; D-2, DEC-3). Files: `listing.py` (`_sort`),
  `listing_query.py` (`plan_terms` builds `sort_value`, `PAGE_BY_SLOT`, `items_of`),
  `keyset_query.py` (`KEYED_BY_SLOT`), `list_request.py` (`sort_keys`), `cursor.py`. Test first: TC-5,
  TC-8 (`sort_on_graph`). Accept: they pass; `checked_sort` unchanged.
- [x] 1.4 Stamps in summaries, and the routes (api; D-2, DEC-3, DEC-4). Files:
  `api/services/summaries.py` (`checked_fields`, `item_of`, `item_keys`),
  `api/entrypoints/catalogue_routes.py` (`_SummaryRead`: `summary_stamps`),
  `sparql_catalogue.py` (`_SUMMARY`'s stamp branch), `cursor.py` (`summary_stamps`), the
  listing's OpenAPI parts (repeatable equality parameters, the four sort keys, two summary
  properties). Test first: TC-3, TC-6, TC-7, TC-8 (`summary_stamps`). Accept: they pass; the
  TC-3 row change is the only existing assertion changed.
- [x] 1.5 Stage 1 close (lead). `tests/integration/store/test_listing_queries_fuseki.py` (new)
  with TC-13's any-of and stamp parts; the OpenAPI and TypeScript goldens refreshed; CHANGELOG
  **BREAKING** entry with RISK-3's migration; the listings how-to (docs) names repeats, the stamp
  keys and fields, with `:page-checked:` moved; `make check-all`, `make test-containers`,
  `make check-docs`, `make check-map`; review per the appetite; PR. Accept: all green.

## 2. Stage 2: held by a collection (#771)

Wave A: 2.0, 2.1 (lead, alone). Wave B: 2.2. Wave C: 2.3. Wave D: 2.4.

- [x] 2.0 Stage start (lead). Stage 1 merged; branch `feat/listing-queries-2`; `make reindex-graph`
  (graph only suffices); GitNexus impact on `http_list_request`, `DocumentApi.listing`,
  `plan_terms` (design § Anchors re-read at 2.0, D-8, D-9).
- [x] 2.1 The models and the parameters (a builder, alone in the stage worktree, P-0063; [D-3](design.md#d-3-held-by-a-collection-dec-5-to-dec-7),
  DEC-5, DEC-7). `rp_persistence_services.yaml`: `held_by`, `not_held_by`, `held_deep` on
  `ListRequest`; `plan_held_by`, `plan_not_held_by`, `plan_held_deep`, `held_iris`,
  `excluded_iris` on `ListPlan`. `list_parameters.py`: the three reserved names and their
  refusals. `make generate`, the refresh targets. Test first: TC-9. Accept: TC-9 passes; the
  regenerated diff adds exactly those eight slots.
- [x] 2.2 The plan, the query and the cursor (services; D-3, DEC-7). Files: `listing.py`
  (`plan` copies the three), `listing_query.py` (`plan_terms`), `cursor.py` (`fingerprint`).
  Test first: TC-10, TC-8 (membership part). Accept: they pass.
- [x] 2.3 The resolution and the route (entrypoints; D-3, DEC-6). Files:
  `api/entrypoints/listing_membership.py` (new, `held_plan(kit, caller, access, plan)`:
  `Gate.authorised`, then `kit.authorise` on the collection, then `kit.collaboration`),
  `document_api.py` (`listing` calls it), the listing's OpenAPI parts (the three parameters when `has_collections`). Test
  first: TC-11, TC-12. Accept: they pass.
- [x] 2.4 Stage 2 close (lead). TC-13's membership part and its timing of about 1,000 members
  (RISK-1): the time per page in the PR; above one second, a follow-up issue drafted for the
  owner. Goldens refreshed; the how-to gains the three parameters; CHANGELOG entry; the gates of
  1.5; review; PR. After merge: comment on #771, #879, #881 with the release that carries them.

## Open issues

- None blocking. Q-5 answered (round 2): 404 / 403 as the members route (DEC-10).
- Follow-up (stage 1 review F8, under the floor): lift the hop-nesting loop shared by
  `any_of_patterns` and `listing._path_patterns` into one helper beside `core.domain.sparql`
  `hop_patterns`, and move `split_any_of` back into `listing.py` once it is under its ceiling;
  why: one place for the hop nesting, and the plan built in the listing module. (Stage 2 did the
  first half, D-8: `any_of_patterns.nested_hops`; `split_any_of` stays.)
- Follow-up #963 (stage 2 review S2-1; the owner chose a follow-up, 2026-12-07): a cap on a listing's resolved members
  (`MAX_HELD`, a 400 above it); why: a collection of 100k aggregates makes a query of megabytes on
  every page, and only 1,000 is measured.
- Follow-up (stage 2 review S2-2 to S2-8, under the floor): the small test and tidy items listed in
  design.md § Stage 2 review; why: none changes behaviour, each makes the code or tests clearer.

## Roadmap

- [x] 0.1 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 2.0 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4

## Verification

Each stage: its TCs green, `make check-all` and `make test-containers` green, `openspec validate
listing-queries --strict`; the PLAN gated ≥ 9/10 (`evidence/clarity-gate.md`) before 0.1.
