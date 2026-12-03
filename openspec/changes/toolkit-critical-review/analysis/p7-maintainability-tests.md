# P7 maintainability and tests: splits, redundancy, run strategy

Pass P7 (task 4.2, member M6). Question: where to split or merge; which tests prove what; how to
need fewer full runs? It answers the three DEC-16 questions (redundant tests, generate or configure
instead, a run strategy) and the splits and merges of D-1. Everything below is read at
`1431881bb`, on 2026-12-03. No test was run: times come from `.test_durations`, the CI logs and the
durations table of `develop/index.adoc`.

Method and scratch (read-only, in `temp/M6/` of the worktree): `analyse.py`, `analyse2.py` and
`analyse3.py` read `tests/audit/scenario-map.csv` and `.test_durations` with `csv` and `json` and
write `analysis.out`, `analysis2.out`, `analysis3.out`. The overlap lists the owner needs for the
reductions are `overlap_feature_unit.csv` (151 scenarios), `overlap_container_unit.csv` (89) and
`overlap_adversarial.csv` (54). The nightly logs are `fail_46978161565.log` and
`fail_47017650365.log` (`gh run view <id> --log-failed`).

Two caveats apply to every time below. `.test_durations` holds unit tests only (F-P0-012), and it
was recorded by `make test-durations` on parallel workers (`Makefile:279-280`), so the absolute
seconds carry the load of that run; shares and ratios are sound, absolute savings are estimates.
It is also stale: 1,438 of the 5,180 mapped unit functions, in 211 files, have no entry
(F-P7-008).

## 1. Summary

**The suite is slow because of set-up, not because of repetition.** The scenario map shows little
duplication: of 1,060 mapped spec scenarios, 614 have one test and 895 at most two; only two have
ten or more, and the most-proven one (21 tests) is mostly distinct equivalence classes. The cost
is concentrated in tests that build a whole service. The 66 unit files that build a `ToyService`
(all of `tests/unit/api` plus the grep matches) hold 28 % of the recorded unit ids and 68 % of the
recorded unit time (0.91 s per id against 0.17 s for the rest). That 68 % is the time of every
test in those files, not the cost of the build. About 20 of the files build no service per test.
At the measured 0.53 s per build, the builds cost at most about 1,120 s, 40 % of unit time.
Sharing the service would save an estimated 20 to 40 % of unit serial time without dropping a
test (S1, with its assumption). Deleting every overlap found would save less than 10 %.

Top findings:

1. **F-P7-001 (high).** Per-test service builds cost up to about 40 % of unit time (at most
   2,119 builds × 0.53 s). Recommended: a shared service per module or worker, with each test in
   its own tenant.
2. **F-P7-010 (medium), building on F-P2-001 and F-P2-002.** Both nightly failures are one
   whole-pipeline `slow` test that passes the 120 s timeout (P2). P7 adds three facts:
   - the test runs the generator CLI four times;
   - its stack ends in the TypeScript step;
   - it passed in the last green run.

   So this is a timing failure, not a wrong result. P2 asked P7 to give the generator lane its
   place. Recommended: run the lane on PRs that touch the generator or its inputs (path-filtered),
   in shards, with an explicit timeout for whole-pipeline tests (S8).
3. **F-P7-011 (medium).** Per test, CI is 6 to 10 times slower than a local run. Feature: 361
   tests in 973 s on CI (2.7 s each) against 99 in 45 s locally (0.45 s). Generator: 2,680 in
   1,599 s on CI (0.6 s each) against 1,780 in 1 min 46 s locally (0.06 s). The test count grew
   too: the feature lane grew from 1 min 51 s in a week (F-P2-003). Sharding the feature and
   generator jobs, as the unit job already is, is the largest lever on CI wall time. Per-scenario feature
   times, which F-P2-003 asks for, need a timed run that this EPIC does not make (S3).
4. **F-P7-015, F-P7-016 (high).** Split first `session.py` (F-P0-001, F-P1A-001), then the API
   modules `kit.py`, `documents.py`, `router.py` and `openapi.py` (F-P0-002, F-P1B-001,
   F-P1B-002). Do the API split together with the fixture change and a use-case port, so the
   router tests stop needing a full kit.
5. **F-P7-012, F-P7-013 (medium).** Two hand-kept lists should be generated:
   - the public facade, whose names are kept in three hand lists and checked by 228 parametrised
     cases;
   - the 7,034-row scenario map, which a person updates by hand. 63 % of its rows stop at the
     requirement, which also limits how far any redundancy audit can see.

Unexpected:

- `.test_durations` is stale. The nightly shards are balanced on data from 2026-11-22, which
  explains F-P0-017.
- 423 ids not marked `slow` each record 2 s or more (59 % of the time). This is under load, so
  they are candidates, not proven slow tests.
- The test that fails every night passed in the last green run, whose head already contained its
  commits.
- The 46 unmapped generator tests guard code structure (module size, pass signatures) from design
  decisions. That is a check, not a spec scenario.

Limits:

- There are no per-test times for the feature, integration, e2e or generator tiers (F-P0-012).
  Their effects are estimated from CI job totals and the durations table.
- Splits are proposed from P0 metrics and P1 findings (under sample verification). They were not
  re-derived from GitNexus clusters: this worktree's index was not used.

## 2. Splits and merges

Ranked by the evidence that one change would pay back: size, summed complexity, churn following
renames (P0 metrics 3, 5, 6), the P1 finding, and the test time the change touches.

| Rank | Module or group | Evidence | Proposal | Tests it touches | Finding |
|---|---|---|---|---|---|
| 1 | `rdf_persistence/persistence/services/session.py` | 2,235 lines, summed CC 334, 119 functions, 104 commits (F-P0-001); six concerns in two classes (F-P1A-001); three overlapping write paths (F-P1A-023) | Split by concern behind the same `Session` face: reads, write request and transaction, relay outbox, loaded graphs, key report | `tests/unit/persistence` 830 ids, 136.7 s (cheap, fast feedback while splitting) | F-P7-015 |
| 2 | API: `api/entrypoints/kit.py`, `api/services/documents.py`, `router.py`, `openapi.py`, `prefix_routes.py` | four modules of 949 to 1,172 lines, 49 to 89 commits, 7,227 hand lines (F-P0-002, F-P1B-027); `ServiceKit` is both composition root and a 30-operation façade (F-P1B-001); `Documents` holds six concerns (F-P1B-002); `prefix_routes` imports ten private names of `openapi` (F-P1B-009); entrypoints reach into library services (F-P1B-008) | Separate wiring from per-concern façades; split `Documents` into parse, validate, render, summary; move shared OpenAPI helpers to a public module; route entrypoints through `api/services` use cases | `tests/unit/api` 1,379 ids, 1,571.7 s (56 % of unit time) | F-P7-016 |
| 3 | `rdf_persistence/schema/services/schema_structure.py` | 901 lines, summed CC 270, 52 commits; a generator input, so every edit stops all pytest sessions until `make generate` (F-P0-006); generator-only helpers in it (F-P1A-005); 28 generator imports (F-P1B-017) | Move the generation-only functions to `rdf_persistence_generation` (or a narrow schema-interpretation module), so most edits stop touching a manifest input | generator lane (no per-test times); `tests/unit/schema` 155 ids, 19.9 s | F-P7-017 |
| 4 | `rdf_persistence/testkit/` test-control tooling (`run_queue.py`, `selection_data.py`, `changed_tests.py`, `reaper.py`, `wide_run.py`, `memory*.py`) | a documented consumer feature (`docs/modules/ROOT/pages/user-manual/test.adoc:375-413`), so F-P0-013 and F-P1A-006 are refuted as "private tooling"; it is still about 1,600 lines in the runtime wheel, with nothing to do with persistence at run time (`wc -l`, F-P1A-006 evidence) | Owner's question, not a defect: keep it, or ship it as an optional extra (for example `rdf-persistence[test-control]`) so that a production install does not carry it | `tests/unit/testkit` 623 ids, 80.5 s | F-P7-018 |
| 5 | `rdf_persistence/tenancy/services/tenancy.py` | 1,047 lines, 61 commits following renames (F-P0-005); 20 constructor parameters, five concerns (F-P1A-020) | Split routing, lifecycle, restore | `tests/unit/tenancy` 790 ids, 309.6 s | F-P7-019 |
| 6 (merge) | `collaboration/services/aggregate_validators.py` three registries; provenance in three places | three registries of one structure (F-P1A-009); provenance split across `provenance`, `persistence/decoding.py`, `collaboration/aggregate_activities.py` (F-P1A-029); activity id minted in three places (F-P1A-011) | Merge into one keyed-rule registry; one home for provenance and activity ids | `tests/unit/collaboration` 930 ids, 503.2 s (time mostly from service builds, F-P7-001) | F-P7-020 |

Not proposed: splitting test files for selection. `make test-changed` selects by what each test
executed (testmon), not by file (`develop/testing.adoc:204-206`), so a smaller file does not select
fewer tests. The 45 `*_adversarial` unit files (1,089 s, 38 % of unit time) are a role split
(the adversarial tester's tests), not duplication. Only 54 scenarios are proven in both an
adversarial file and a base file (F-P7-021).

## 3. Test redundancy (DEC-16 question 1)

### 3.1 The map

`tests/audit/scenario-map.csv`: 7,034 rows, 6,948 distinct tests (61 carry more than one row), 26
values in `capability` (25 `rp-*` and none). By level: requirement 4,441 (63 %), scenario 1,805
(26 %), capability 731 (10 %), none 57 (1 %). 325 distinct requirements are named, and 1,060
distinct scenarios.

### 3.2 Rows per capability and tier

Rows per tier (`analyse.py` section A). `unit s` is the recorded `.test_durations` time of the
capability's unit tests that matched (the generator and catalogue tiers have none).

| Capability | unit | feature | integ. | e2e | perf | gen/unit | gen/feat. | gen/integ. | gen/e2e | Total | Reqs | Scenarios | unit s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rp-service-api | 1,091 | 124 | 28 | 3 | 1 | 2 | 0 | 0 | 0 | 1,249 | 59 | 285 | 880.8 |
| rp-generation | 162 | 16 | 0 | 0 | 0 | 648 | 29 | 26 | 6 | 887 | 51 | 147 | 52.1 |
| rp-aggregate-store | 584 | 12 | 75 | 0 | 5 | 0 | 0 | 0 | 0 | 676 | 22 | 85 | 107.9 |
| rp-tenancy | 421 | 11 | 20 | 1 | 0 | 5 | 0 | 0 | 0 | 458 | 16 | 55 | 352.8 |
| rp-testkit | 401 | 8 | 5 | 1 | 1 | 16 | 0 | 0 | 0 | 432 | 31 | 79 | 56.6 |
| rp-iri-policy | 397 | 5 | 4 | 1 | 0 | 6 | 0 | 0 | 0 | 413 | 11 | 35 | 111.9 |
| rp-uml-import | 0 | 0 | 0 | 0 | 0 | 309 | 55 | 10 | 0 | 374 | 16 | 69 | 0 |
| rp-schema-migrations | 263 | 4 | 14 | 0 | 0 | 82 | 8 | 0 | 0 | 371 | 6 | 28 | 127.3 |
| rp-reference-collections | 276 | 4 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 294 | 8 | 36 | 208.1 |
| rp-workflow | 231 | 7 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 244 | 12 | 40 | 169.7 |
| rp-messages | 191 | 15 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 208 | 7 | 16 | 61.5 |
| rp-events | 166 | 7 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 178 | 6 | 13 | 232.6 |
| rp-developer-checks | 170 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 178 | 20 | 30 | 12.6 |
| rp-reverse-references | 144 | 2 | 12 | 0 | 0 | 2 | 0 | 0 | 0 | 160 | 3 | 12 | 87.0 |
| rp-access | 116 | 3 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 127 | 9 | 18 | 145.2 |
| rp-identity | 103 | 8 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 121 | 4 | 14 | 41.6 |
| rp-package-boundaries | 110 | 3 | 0 | 2 | 0 | 3 | 0 | 0 | 0 | 118 | 8 | 14 | 33.8 |
| rp-discussion | 108 | 0 | 8 | 0 | 1 | 0 | 0 | 0 | 0 | 117 | 4 | 6 | 139.1 |
| rp-catalogue | 73 | 15 | 13 | 0 | 3 | 0 | 0 | 0 | 0 | 104 | 10 | 40 | 0 |
| rp-observability | 66 | 9 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 76 | 5 | 14 | 12.7 |
| rp-settings | 66 | 6 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 73 | 2 | 6 | 18.8 |
| rp-metamodel | 47 | 0 | 6 | 0 | 0 | 11 | 0 | 0 | 0 | 64 | 8 | 7 | 7.5 |
| (none) | 11 | 0 | 0 | 0 | 0 | 46 | 0 | 0 | 0 | 57 | 0 | 0 | 0.1 |
| rp-file-store | 22 | 0 | 5 | 1 | 0 | 0 | 0 | 0 | 0 | 28 | 1 | 2 | 13.3 |
| rp-prefix-registry | 18 | 7 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 26 | 5 | 9 | 0 |
| rp-release | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 |

`rp-catalogue` and `rp-prefix-registry` show 0 s although they have unit rows: none of their unit
tests has a recorded duration (stale data, F-P7-008).

### 3.3 Scenarios proven many times, and at several tiers

Tests per scenario (1,060 scenarios): 1 → 614; 2 → 281; 3 → 101; 4 → 41; 5 → 7; 6 → 8; 7 → 1;
8 → 4; 9 → 1; 10 → 1; 21 → 1. 282 scenarios are proven at two or more tiers, 27 at three or more.

The most-proven scenarios:

| Capability | Requirement | Scenario | Tests | Tiers | Verdict |
|---|---|---|---|---|---|
| rp-reference-collections | A collection may nest collections of its own kind | a cycle | 21 | unit 21 (2 files) | mostly distinct classes: 9 `walk_from` graph shapes (0 s each), refusals by add, replace, transaction. Overlapping pairs: `test_the_refusal_of_a_four_cycle_names_neither_shelf_between` (nesting_adversarial) with `test_the_refusal_of_a_cycle_names_no_shelf_between_the_two_ends` (nesting_cycles); `test_three_replaces_of_one_transaction_close_a_cycle_whatever_their_order` (3.56 s) with `test_a_cycle_closed_by_two_replaces_of_one_transaction_is_refused_at_the_second` |
| rp-reference-collections | Collections state their members with dct:hasPart | stored collections are migrated | 10 | unit 8, integration 2 | review: 6 in `tests/unit/tenancy/test_migrate_dataset.py` |
| rp-aggregate-store | SPARQL is never built by concatenating input | an injection attempt | 9 | unit 7, integration 2 | keep: injection classes differ per template kind |
| rp-schema-migrations | Migrations run once, in order, and leave a tenant usable | what a migration leaves alone | 8 | unit 6, integration 2 | review |
| rp-service-api | Plain JSON by default, RDF serialisations on request | the same book in every RDF serialisation | 4 | unit 2, feature 1, integration 1 | 41.5 s of unit time for one scenario |

Scenarios at three tiers (27) cluster in `rp-service-api` (representations, transactions, language
tags), `rp-tenancy` (application space, stores, sweep) and `rp-aggregate-store` (dependent parts).
The full list is in `analysis.out` section B.

### 3.4 Overlaps between tiers

| Overlap | Scenarios | Tests on the cheaper side | Unit time | Keeps proving if reduced |
|---|---|---|---|---|
| feature and unit prove the same scenario | 151 of the 248 scenarios the feature tier proves | 204 unit tests | 134.7 s (4.8 % of unit) | the feature scenario (business language, the PR gate) when the unit twin repeats the same HTTP path; the unit test when it pins a different class |
| integration or e2e and unit | 89 of the 106 scenarios the container tiers prove | 102 container tests | none in CI (containers run locally only) | the unit test over a fake that passes the port's conformance suite (F-P1A-026); keep a container test where the real store matters (concurrency, union graph, size, store errors) |
| adversarial file and base file | 54 scenarios | n/a | n/a | keep: the role split |
| same file, same scenario, four or more functions | 21 groups | 106 tests | 33.3 s | the parametrised table, one case per class with a `# Class:` comment (testing rule 6) |

### 3.5 Equivalence classes repeated

Parametrisation is heavy but mostly cheap. 703 functions are parametrised; 34 have 20 or more
cases (1,439 ids, 266.3 s). The large tables cost little, for example 151 cases of
`test_every_exported_name_imports_from_the_top_level` in 0.2 s. They are not worth cutting. The
cost sits where each case rebuilds a service:

| Function | Cases | s | Why |
|---|---|---|---|
| `tests/unit/api/test_allowed_actions_adversarial.py::test_a_listed_action_is_allowed_and_an_unlisted_one_is_refused` | 54 | 190.0 | `CASES × TARGET_ACTIONS` (`:111-123`); each case builds `scene`, a fresh `ToyService` (`tests/unit/api/conftest.py:21-36`), and sets up the same grants again for each action |
| `tests/unit/api/test_router.py::test_a_book_is_served_in_each_representation_asked_for` | 7 | 33.1 | one service per media type |
| `tests/unit/persistence/test_listing_query.py::test_a_page_holds_the_aggregates_in_order_and_the_total_counts_the_whole_listing` | 50 | 20.7 | per-case data set-up |
| `tests/unit/api/test_openapi.py` two document tests | 31 + 31 | 19.3 | the OpenAPI document rebuilt per case |

Proposal R-2 (F-P7-006): set up each grant `CASE` once (a fixture keyed by the case) and probe
every action against it. It keeps proving that every action in the header is allowed and every
other one refused, for each grant case. Saving: most of 190 s.

### 3.6 Tests mapped to nothing, or weakly

- **57 rows at level `none`.** 46 are generator tests that guard code structure from design
  decisions, not spec scenarios: `test_uml_passes_pure.py` 8 (PD-6), `test_uml_packages.py` 5
  (S3 to S5), `test_uml_context_writes.py` 5 (PD-9), `test_uml_pass_signatures.py` 4 (PD-19a),
  `test_uml_module_size.py` 3 (S5), plus helper and tooling guards. The other 11 are library
  tests: `tests/unit/core/test_http.py` 3 (PD-28a, no spec for the HTTP base, which is related to
  F-P1A-018), `test_exceptions.py` 2, and singles.
- **731 rows at level `capability`**, 630 of them at medium confidence, concentrated in
  `test_service_model.py` (31), `test_schema_structure.py` (28), `test_refresh_map.py` (22) and
  `test_fuseki_store.py` (21).
- **28 rows at low confidence**, for example `tests/unit/api/test_shacl.py` (6).
- **18 of 325 requirements** have exactly one test.

Proposal R-7 (F-P7-007): turn the structure guards into configured checks (import-linter
contracts, ast-grep rules in `make check-quality`), or add one `rp-developer-checks` requirement
that names them. Give the HTTP base a spec requirement.

### 3.7 The reductions, for the owner to decide

| Id | Reduction | Keeps proving | Saves (estimate) |
|---|---|---|---|
| R-1 | Shared service fixture (not a deletion; F-P7-001) | every test as it is | about 560 to 1,120 s unit serial (20 to 40 %; assumption in S1) |
| R-2 | One set-up per grant case in `test_allowed_actions_adversarial.py` | every action listed or refused per case | up to about 190 s |
| R-3 | Per scenario in `overlap_feature_unit.csv`, keep one side where both drive the same HTTP path | the scenario at the side kept | up to 134.7 s unit, or feature minutes on the PR gate |
| R-4 | Per scenario in `overlap_container_unit.csv`, drop the container test where the unit twin runs over a conformant fake and no store-specific behaviour is involved | the scenario, over the fake that the conformance suite holds to the adapter | up to about a quarter of `make test-containers` (102 of 389 tests); nothing in CI |
| R-5 | Fold the 21 same-file groups into parametrised tables; drop the two overlapping cycle pairs | each class, one case each | about 5 to 30 s |
| R-7 | Structure guards become configured checks | the same structural rules | little time; 46 fewer hand-written tests |

## 4. Generate or configure instead (DEC-16 question 2)

### 4.1 In the code

| Item | Today | Generate or configure | Evidence |
|---|---|---|---|
| Public facade | `_LAZY_MODULES` (`rdf_persistence/__init__.py:251`) and `__all__` (`:346`) by hand. `INDEXED_NAMES` is a third copy (`tests/unit/package/test_public_api.py:11`), checked by 151 + 77 parametrised cases. The module has 84 commits (F-P0-004) | One declared list of public names and their modules; generate the facade and the test table from it | F-P7-012 |
| Service wiring | `install_service` takes 23 keyword arguments, and `ServiceKit.__init__` repeats 20 of them | One generated wiring or settings model, the way settings already are | F-P1B-003 |
| Rule registries | three registries of one shape | one keyed registry; the rule kinds as data | F-P1A-009 |
| Migrations | hand-written SPARQL in YAML | migration skeletons from a schema diff (the lock already records schema changes) | F-P1A-022 |
| Roles and workflows on the LinkML-first path | hand-written files | annotations in the LinkML model, generated like the EA path | F-P1B-015 |
| OpenAPI route documentation | `api/entrypoints/openapi.py` 980 lines of hand-built route docs (`RouteDocs`, `TenantOpenApi`, `AggregateOpenApi`; Serena overview) | evaluate generating the per-class operations from the schema, as the API entrypoint models already are (`api/entrypoints/generated/rp_api_entrypoints.py`) | unverified how much is per-class |

### 4.2 In the tests

| Item | Today | Generate or configure | Evidence |
|---|---|---|---|
| Scenario map | 7,034 rows kept by hand ("lists the function ids that have no row yet, for a person to map", `tests/audit/refresh_map.py` docstring); 2,168 rows at medium confidence | a marker on each test naming its spec scenario (`@pytest.mark.spec("rp-x", "requirement", "scenario")`); the CSV is generated, exact, and the audit becomes a query | F-P7-013 |
| Catalogue-completeness tests | testing rule 6 asks for "a test that every rule in the catalogue has a row"; 102 `test_every_*` functions, 23 of them on rows, cases or catalogues | one generic helper that derives the expected keys from the catalogue (schema, enum or registry) | `develop/testing.adoc:70-73`; `grep -rhoE 'def test_every_[a-z_]+' tests` |
| Service fixtures across tiers | `ToyService(` or `served(`: 243 calls in 66 unit files, 52 calls in 36 feature files, 7 calls in 4 integration files; one module-scoped fixture in the feature tier | one fixture plugin with chosen scopes and a tenant per test, shared by unit and feature | F-P7-001 |
| Model builders | `tests/toy.py` (265 lines) hand-builds toy objects | the generator's `testkit/strategies.py` (Hypothesis strategies from a `SchemaView`) and `roundtrip.py` already exist; builders for valid objects can come from the schema | `rdf_persistence_generation/testkit/strategies.py:1` |
| Structure guards | 46 generator tests of module size and pass signatures | import-linter or ast-grep rules | F-P7-007 |

## 5. Run strategy (DEC-16 question 3)

The full runs today:

- **Local `make check-all`.** Measured at 17 min, of which about 10 min queued. The three lanes
  took 3 min 48 s, 45 s and 1 min 46 s on 17 workers (`develop/index.adoc:145`). It runs twice
  per stage (AGENTS.md "Full gates").
- **PR gate.** 16.8 min wall, the feature job is the long pole (F-P0-010).
- **Nightly.** About 28 min wall. The generator job is the long pole; the unit shards take 71 to
  78 shard-minutes (F-P0-011, F-P0-017).

Each option's effect is relative to these.

| # | Option | Expected effect | Cost | Recommend |
|---|---|---|---|---|
| S1 | **Shared service fixture**: build `ToyService` once per module or worker, with each test in its own tenant (as testing rule 12 already does for container tests); tests that change the wiring keep a fresh one | unit serial time about −560 s to −1,120 s (20 to 40 %). Assumption: the saving equals the builds avoided × 0.53 s per build (`develop/index.adoc:134`, per-worker key). The top of the range assumes every one of the 2,119 ids in the 66 files builds one service; the bottom assumes half do, since about 20 files build none. Not measured. The nightly unit shards would shrink in the same proportion (71 → about 43 to 57 shard-min); the local unit lane by about −45 s to −1.5 min of 3 min 48 s; the feature lane likely too (36 files build a service; not measured) | medium: tenant isolation in fixtures, and an audit for tests that change the app. `pytest-randomly` already exposes order dependence | **yes, first**: largest effect, no test lost |
| S2 | **Shard the feature and generator CI jobs** (a matrix, as the unit job is) | PR gate 16.8 min → about 5 to 7 min with 3 shards; nightly generator 28 min → about 8 to 10 min with 3 to 4 shards (linear estimate plus 1 to 2 min set-up per shard) | low effort. More runner-minutes for set-up (GitHub free tier); per-shard coverage must be combined, as the unit shards already are (`make coverage-combine`) | **yes**, after the owner accepts the minutes |
| S3 | **Refresh `.test_durations` on a schedule** (for example a nightly artefact), and record the generator and feature tiers too (F-P0-012) | nightly unit wall 11 to 12.3 min → about 9 to 10 min (shard sum ÷ 8) | trivial | yes |
| S4 | **Second full run per stage by change selection**: after the fix pass, `make test-changed` against the commit of the first `check-all` instead of a second `check-all` | removes one of two full runs per stage (about 6 min of lanes plus queue each) | needs a seed per stage. An uncached seed takes 13 to 14 min, more than the run it saves (`develop/index.adoc:139-140`); P-0022 and P-0049 forbid a seed in a stage | no, until seeds are cached per commit in CI; owner decision |
| S5 | **Contract tests at the HTTP boundary**: router tests against a fake application-service port (F-P1B-008), and one contract suite proving the real services meet the port, like the store, file, identity, event and reader conformance suites (F-P1A-026) | the router unit tests no longer build a kit; overlaps S1; adds a second layer of decoupling | high: needs the API split (F-P7-016) | later, with the API split |
| S6 | **Fewer container tests** (R-4) | `make test-containers` 3 min 34 s → about 2.5 min (−102 of 389 tests, proportional estimate); no CI effect | low; risk of losing store-specific proof if done wholesale | per scenario only |
| S7 | **Generator lock-step tests reuse one generation** (F-P7-010) | removes the nightly timeout; part of 28 min | low | yes, now |
| S8 | **The generator lane's place** (F-P2-001 asks P7). Options: (a) nightly only, as today, with a named owner of red runs; (b) every PR; (c) PRs whose diff touches `rdf_persistence_generation/`, `rdf_persistence/model/`, a manifest `inputs` file or `tests/generator/` (a path filter), in 3 to 4 shards (S2); whole-pipeline tests carry `@pytest.mark.timeout(<s>)` set from their measured time, and the page says the lane runs slow tests (F-P2-002) | (a) no PR cost, regressions found up to a day late (F-P2-001); (b) +about 8 to 10 min sharded on every PR; (c) the same, only on PRs that can break the generator | (b) the most runner-minutes; (c) a path list kept beside the manifests (the `inputs` lists already exist) | **(c)**: catches generator regressions before merge and costs nothing on PRs that cannot break it |

Not proposed: marking the 423 ids of 2 s or more `slow`. Their 1,674.8 s were recorded under
load. Marking them would drop them from the nightly too (`develop/testing.adoc:104-108`), which
hides cost rather than removing it. S1 attacks the cause.

## 6. Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P7-001 | Per-test service builds cost up to about 1,120 s, 40 % of recorded unit time: at most 2,119 builds at 0.53 s each. The 66 files in which they happen hold 2,119 of 7,601 ids and 1,920.0 of 2,828.7 s (68 %; 0.91 s per id against 0.17 s for the rest), but that is the time of every test in those files, not of the builds, and about 20 of the files build no service per test | `tests/unit/api/conftest.py:21-36` (function-scoped `service`, `client`, `scene`); files listed by `grep -rlE 'ToyService\(\|served\(\|\bscene\b' tests/unit` plus all of `tests/unit/api`, timed by `temp/M6/analyse2.py`; one build is 0.53 s with the per-worker key in use (`docs/modules/ROOT/pages/develop/index.adoc:134`; `tests/toy_service.py:74-76`); files without a per-test build, e.g. `tests/unit/api/test_documents.py` (module-scoped `Documents`), per V3 (`verification/stage-C.md`) | high | share the service per module or worker, with each test in its own tenant; keep a fresh service only for tests that change the wiring | none: tests only; MWBv2 can copy the fixture pattern | open |
| F-P7-002 | Spec scenarios are rarely proven many times: of 1,060 mapped scenarios, 614 have one test, 895 at most two, two have ten or more; the most-proven (21 tests) is mostly distinct classes | `temp/M6/analyse.py` section B over `tests/audit/scenario-map.csv`; the 21 tests listed in `temp/M6/analysis3.out` | info | cut time through fixture scope (F-P7-001), not deletion; prune only the pairs in §3.7 | none | open |
| F-P7-003 | 151 of the 248 scenarios the feature tier proves are also proven by 204 unit tests (134.7 s) | `temp/M6/analyse3.py` → `temp/M6/overlap_feature_unit.csv` | medium | the owner keeps one side per scenario where both drive the same HTTP path (R-3) | none | open |
| F-P7-004 | 89 of the 106 scenarios the container tiers prove are also proven at unit, over fakes that the conformance suites hold to the adapters | `temp/M6/overlap_container_unit.csv` (102 container tests); conformance suites F-P1A-026; `make test-containers` 389 tests, 3 min 34 s (`develop/index.adoc:151`) | low | drop the container twin per scenario when no store-specific behaviour is involved (R-4) | none | open |
| F-P7-005 | 27 scenarios are proven at three tiers, mostly service-api representations and transactions, tenancy application space and stores, and dependent parts | `temp/M6/analysis.out` section B, "scenarios at >=3 tiers" | low | keep the e2e copy only where it proves wiring the lower tiers cannot | none | merged into F-P7-004 |
| F-P7-006 | One parametrised test costs 190 s: 54 cases, each building a fresh service and setting up the same grants again | `tests/unit/api/test_allowed_actions_adversarial.py:111-123`; `.test_durations` 190.0 s over 54 ids; the file 293.5 s (F-P0-009) | medium | set up each grant case once and probe every action against it (R-2) | none | open |
| F-P7-007 | 57 tests map to no spec requirement, 46 of them generator structure guards from design decisions; 731 rows map only to a capability | `scenario-map.csv` level `none` (e.g. `tests/generator/unit/test_uml_passes_pure.py` PD-6, `test_uml_module_size.py` S5, `tests/unit/core/test_http.py` PD-28a); level `capability` 731 rows, 630 medium confidence | low | turn the structure guards into import-linter or ast-grep checks, or name them in `rp-developer-checks`; give the HTTP base a requirement | none | open |
| F-P7-008 | `.test_durations` is stale: 1,438 of the 5,180 mapped unit functions, spread over 211 files, have no entry; 126 mapped files have no entry at all, 116 of them added after the 2026-11-22 refresh. The nightly shards are balanced on old data | `temp/M6/analysis.out` section H (`:1-7`); add dates by `git log --diff-filter=A` (V3, `verification/stage-C.md`); last committed 2026-11-22 (`6ae9c6432`, F-P0-017); `make test-durations` is manual (`Makefile:279-280`) | low | refresh it on a schedule and record the other tiers (S3) | none | open |
| F-P7-009 | 423 ids not marked `slow` record 2 s or more each, 1,674.8 s (59 % of the recorded time) | `.test_durations` (non-slow lane only, `Makefile:280`); recorded under parallel load, while the slow rule measures a test alone (`develop/testing.adoc:98-99`) | low | do not mark them; fix their set-up (F-P7-001) and confirm with `make profile-tests` | none | open |
| F-P7-010 | Builds on F-P2-001 and F-P2-002 (the failure itself). The test that fails every night runs the generator CLI four times and is stopped inside the TypeScript step. It passed in the last green run, whose head contained its commits, so this is a timing failure on the CI runner, not a wrong result | `gh run view 46978161565 --log-failed` (head `5b76e1ffc`, 2026-12-02) and `47017650365` (head `87d9f2f41`, `main`, 2026-12-03): `FAILED tests/generator/unit/test_lock_step.py::test_a_reset_is_accepted_recorded_kept_by_a_plain_run_and_dropped_at_a_new_version - Failed: Timeout (>120.0s)`, `1 failed, 2707 passed, 1 xfailed in 1682.44s` / `1666.55s`; stack `test_lock_step.py:495` → `rdf_persistence_generation/extensions/typescript.py:136` → `rdf_persistence/schema/services/schema_structure.py:192` (`is_lang_range`) → `SchemaView.__hash__`; test body `tests/generator/unit/test_lock_step.py:477-496`; `git merge-base --is-ancestor 242b2ff1a dbf64088e` true (last green `46870852396`) | medium | reuse one bootstrapped generation in the lock-step tests, give whole-pipeline tests an explicit timeout, and decide the lane's place (S8: path-filtered on PRs, in shards); check `SchemaView` hashing in the TypeScript step, a hot spot the stack suggests (unverified) | none | open |
| F-P7-011 | Per test, CI runs 6 to 10 times slower than a local run: feature 2.7 s against 0.45 s per test, generator 0.6 s against 0.06 s. The test counts grew as well (feature 99 → 361, generator 1,780 → 2,680), so both the count and the per-test speed explain the CI times | `develop/index.adoc:145-146` (2026-11-25, 17 workers: feature 99 tests in 45 s, generator 1,780 in 1 min 46 s); `gh run view 47197226926`: feature `361 passed in 973.32s` (16.8 min job); `gh run view 46870852396`: generator `2680 passed, 1 xfailed in 1599.26s` (27.2 min job); F-P2-003; CI runs `-n auto` (`Makefile:81`) and the log states no worker count | medium | shard the feature and generator jobs (S2) | none | open |
| F-P7-012 | The public facade's names are kept in three hand lists and checked by 228 parametrised cases | `rdf_persistence/__init__.py:251` (`_LAZY_MODULES`), `:346` (`__all__`); `tests/unit/package/test_public_api.py:11` (`INDEXED_NAMES`), `:104-107`; `.test_durations` 151 + 77 cases; 84 commits (F-P0-004) | medium | declare the public names once and generate the facade and the test table | low: the exported names stay | open |
| F-P7-013 | The scenario map is kept by hand, and 63 % of its rows stop at the requirement, which limits any redundancy audit | `tests/audit/refresh_map.py` docstring ("for a person to map"); `scenario-map.csv` levels: requirement 4,441, scenario 1,805, capability 731, none 57; confidence medium 2,168 | medium | declare the scenario on each test with a marker and generate the CSV | none | open |
| F-P7-014 | The testing page says the nightly leaves the slow tests out, but the nightly generator lane runs them: `make test-generator` selects no `not slow`, and the failing nightly test is marked `slow` | `develop/testing.adoc:104-108`; `Makefile:287-289` (`-m "(unit or feature or integration) ..."`); `tests/generator/unit/test_lock_step.py:477` | low | keep the slow tests in the generator lane, since they are its whole-pipeline proofs, and correct the sentence at `:104-108` (the page already says so at `:34-35`) | none | merged into F-P2-002 |
| F-P7-015 | Split `session.py` first: the strongest hotspot on every axis, and its tests are cheap | F-P0-001, F-P1A-001, F-P1A-023; `tests/unit/persistence` 830 ids, 136.7 s (`.test_durations`) | high | split by concern behind the same `Session` face in a follow-up EPIC | low: the public methods stay (F-P1A-001) | open |
| F-P7-016 | Split the API modules together with the fixture change and a use-case port, because their tests are 56 % of unit time and most of them build a full kit (`test_documents.py` and about 20 small files do not) | F-P0-002, F-P1B-001, F-P1B-002, F-P1B-008, F-P1B-009; `tests/unit/api` 1,571.7 s; F-P7-001 | high | one EPIC: the kit's wiring apart from its façades, `Documents` split, entrypoints through `api/services`, router tests on a port contract (S5) | medium: `kit.*` names may move (F-P1B-001) | open |
| F-P7-017 | Move the generator-only functions out of `schema_structure.py`, so that fewer edits touch a manifest input that stops every pytest session | F-P0-006, F-P1A-005, F-P1B-017; AGENTS.md "Guards for builders" | medium | move `write_set`, `generation_view`, `apply_defaults`, `generated_schemas`, `python_package_of`, `is_toolkit_schema` to the generator or a narrow schema module | none | open |
| F-P7-018 | The `testkit` test-control tooling is a documented consumer feature (F-P0-013 and F-P1A-006 are refuted as "private tooling"), yet about 1,600 lines of it ship in the runtime wheel | `docs/modules/ROOT/pages/user-manual/test.adoc:375-413`; `rdf_persistence/testkit/run_queue.py`, `selection_data.py`, `changed_tests.py`, `reaper.py`, `wide_run.py`, `memory*.py` (`wc -l`) | low | the owner decides whether to keep it in the wheel or ship it as an optional extra | low: a consumer that uses it adds the extra (MWBv2 use unverified) | open |
| F-P7-019 | Split `tenancy.py` into routing, lifecycle and restore | F-P0-005, F-P1A-020; `tests/unit/tenancy` 790 ids, 309.6 s | medium | split after `session.py` | low | open |
| F-P7-020 | Merge the three rule registries into one, and give provenance and activity ids one home | F-P1A-009, F-P1A-011, F-P1A-029 | low | one keyed registry; one provenance module | none | open |
| F-P7-021 | The 45 adversarial unit files hold 38 % of unit time but are a role split, not duplication: only 54 scenarios are proven in both an adversarial and a base file | `temp/M6/analysis.out` section G: 45 files, 1,089.0 s, 2,042 ids; `overlap_adversarial.csv` | info | none | none | open |

## Open questions

1. R-3: for the 151 feature and unit overlaps, which side does the owner prefer by default? The
   feature scenario is on the PR gate; the unit test is cheaper to run.
2. S2: does the owner accept the extra runner-minutes for sharding the feature and generator jobs?
3. S8 (F-P2-001): where does the generator lane run? Recommended: path-filtered on PRs, in
   shards.
4. F-P7-018: should the test-control tooling stay in the runtime wheel or become an optional
   extra?
5. S4: should a seed cached per commit in CI make a change-based second run possible, given
   P-0022 and P-0049?
6. F-P7-013: is a per-test spec marker acceptable as the source of the scenario map?
7. F-P7-010: is the timeout a regression in the TypeScript step between `dbf64088e` and
   `5b76e1ffc` (56 commits; 18 files changed under `rdf_persistence_generation/`, `rdf_persistence/schema/` and `tests/generator/`, by `git diff --stat dbf64088e 5b76e1ffc`), or runner load? Settling it needs a
   timed run, which this EPIC does not do.
