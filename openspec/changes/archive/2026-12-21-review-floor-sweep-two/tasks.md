> Derives from: EPIC `review-floor-sweep-two` ([proposal.md](proposal.md)), DEC-1 to DEC-8; issues #1057, #949, #692, #698 (item 2). Design: [design.md](design.md).

**Builder guards (pasted word for word from AGENTS.md).** Guards for builders (shared machine; lanes share core slots, [`develop/testing.adoc#test-control`](../../../docs/modules/ROOT/pages/develop/testing.adoc)): never run by hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a process by PID only, never `pkill -f` or any kill by pattern. A task that edits a file listed under `inputs` of an `rp-manifest.json` (the generator package and the library modules in `rdf_persistence_generation/library_interface.py` `READING`) stops every pytest session until `make generate` runs: its brief says so, and its builder works in its own worktree and runs `make generate` there. No task here edits such a file (proposal, No-gos).

**Gates per task.** Narrow: `uv run pytest <edited test file>` (red, then green where the task is test-first), `make lint`. Task: `make lint check-quality`, once, in the background. Commit trace: `Refs: review-floor-sweep-two <task> <D-n>`.

**Tests moved or rewritten.** None moves tier; all stay in `tests/unit/**`, run by the unit lane.
TC-1.5f in `tests/unit/tenancy/test_tenant_dump.py` (task 1.4) still proves a failing restore
leaves nothing, and now the close order. TC-2.1f in `tests/unit/api/test_write_round_trips.py`
(task 1.6) still proves the 200 and one `vet_root`, and now the body. The `FAMILIES` rows of
`tests/unit/api/test_declined_routes.py` (task 1.8) all stay; two are added.

**Scenario map.** The new R-13 test carries `rp-release` "a release carries its wheel" (design
[D-2](design.md#d-2)); the other new tests sit in files whose module markers already cover them.
The lead checks the scenario map at the close (task 1.14).

## 1. Stage 1: the 6 tests, then the 8 refactors

Stage start (lead): once the coordinating session grants the reindex slot, `make reindex-graph`,
then GitNexus `impact` on `Aggregates._transformed`, `Aggregates._replace_triples`,
`Session.completed`, `checked_families` and `aggregate_validators.py`; the planner's reading is
stale (design RISK-5). HIGH or CRITICAL goes to the developer. Order: 1.1 to 1.6 in any order,
then 1.7 to 1.10 and 1.13, then 1.11 before 1.12 (same file), then 1.14 ([D-1](design.md#d-1)).
If `split-the-themes` has landed, find each item by its symbol in the design's anchors table
(RISK-1).

- [x] 1.1 Pin the release workflow's wheel checks and upload · [D-2](design.md#d-2) · #1057 R-13 · small 20
  - Files: `tests/unit/tooling/test_ci_workflows.py`
  - Steps: add one test with the `rp-release` marker of D-2; read job `build` of `release.yaml` through `load_workflow` and `steps_of`; assert the three facts of D-2. Show it red once by asserting a wheel name that is not in the file, then correct it.
  - Keep: every existing test and the module `pytestmark`.
  - Done when: the new test is green and names both wheels and the upload.

- [x] 1.2 Pin that httpx reads `urllib.request.getproxies` · [D-3](design.md#d-3) · #1057 R-38b · small 15
  - Files: `tests/unit/core/test_http.py`
  - Steps: add one test using the `no_proxy_environment` fixture and the `monkeypatch.setattr(httpx._utils, "getproxies", ...)` of D-3; assert the https transport's pool type is `AsyncHTTPProxy`.
  - Keep: `_http.py` unchanged.
  - Done when: the new test is green on httpx 0.28.1.

- [x] 1.3 Refuse a bad query on the comments thread · [D-4](design.md#d-4) · #949 6a · small 12
  - Files: `tests/unit/api/test_thread_routes.py`
  - Steps: add `test_a_query_other_than_limit_and_offset_in_range_is_refused`, parametrised `["sort=label", "limit=0", "limit=201"]`, through `thread(commenting, query=...)` and `assert_problem(response, 400, "bad-query")`.
  - Keep: `thread_routes.py` unchanged.
  - Done when: the 3 cases are green.

- [x] 1.4 Prove a failing restore closes the generator before the tar · [D-5](design.md#d-5) · INV-3 · #1057 R-8 · small 25
  - Files: `tests/unit/tenancy/test_tenant_dump.py`
  - Steps: rewrite TC-1.5f to record `"generator"` and `"tar"` in one list `order` as D-5 says; assert `order == ["generator", "tar"]`. Run it green. Plant the fault (in `tenant_dump.restore`, replace `async with aclosing(_blobs_async(head, budget)) as blobs:` by a plain `blobs = _blobs_async(head, budget)`), run it red, revert the fault, run it green.
  - Keep: `_spy_tar_close` (TC-1.5d, TC-1.5g use it); the "leaves nothing" assertions; `tenant_dump.py` unchanged in the diff.
  - Done when: TC-1.5f is green, was seen red with the fault, and `git diff` shows no change to `tenant_dump.py`.

- [x] 1.5 Count `_planning_read`'s stored reads in a batch PUT · [D-6](design.md#d-6) · INV-1 · #1057 R-22 · small 45
  - Files: `tests/unit/api/test_write_round_trips.py`
  - Steps: with the TC-2.1h pattern of D-6, add one test parametrised over two guards: a policy with slot rules expects 1 planning read; a policy without slot rules asserts `has_slot_rules is False`, then expects 0.
  - Keep: `aggregates.py` unchanged; TC-2.1g and TC-2.1h as they are.
  - Done when: both cases are green on today's code.

- [x] 1.6 Assert the tenant-root replace answers its body · [D-7](design.md#d-7) · #1057 R-24 · small 3
  - Files: `tests/unit/api/test_write_round_trips.py`
  - Steps: in TC-2.1f add `assert response.json()["label"] == "Ghent"` after the status check.
  - Keep: the 200 and `vetted == [scene.tenant_iri]` assertions.
  - Done when: TC-2.1f is green with the body assertion.

- [x] 1.7 Move `WITH` and `WITH_LABEL` beside `DEEP` · [D-13](design.md#d-13) · #698 item 2 · small 10
  - Files: `rdf_persistence/api/entrypoints/route_doc_constants.py`, `rdf_persistence/api/entrypoints/reach_queries.py`, `rdf_persistence/api/entrypoints/aggregate_openapi.py`
  - Steps: define `WITH = "with"` and `WITH_LABEL = "label"` in `route_doc_constants.py`; `reach_queries.py` imports them instead of defining them; `referrers()` in `aggregate_openapi.py` uses `query(WITH, Schema(type="string", enum=[WITH_LABEL]), ...)`. Pinned by `tests/unit/api/test_openapi.py` (`test_the_contract_shows_the_referrers_route_of_every_aggregate_class`, `test_no_other_operation_takes_with`) and `tests/unit/api/test_referrers_route.py` `test_refused_queries`.
  - Keep: the OpenAPI document byte for byte.
  - Done when: those three tests are green and `"with"` appears once as a literal across the three files.

- [x] 1.8 Refuse a bare string in `declined_routes` by name · [D-8](design.md#d-8) · DEC-7 · #949 6b · small 8
  - Files: `tests/unit/api/test_declined_routes.py`, `rdf_persistence/api/entrypoints/route_assembly.py`
  - Steps: add the two `FAMILIES` rows of D-8; run red (`a-bare-string` fails, the text names `c`); add the guard of D-8 first in `checked_families`; run green.
  - Keep: `""` accepted; the existing message for a misspelt family.
  - Done when: all `FAMILIES` rows are green.

- [x] 1.9 Build the budget refusal in one function · [D-9](design.md#d-9) · #1057 R-34 · small 10
  - Files: `rdf_persistence/tenancy/services/tenant_archive.py`
  - Steps: add `_over_budget(limit)` returning the `InvalidBody` with today's text, verbatim; `_Budget.charge` and `_Counted.read` raise it. Pinned by the budget tests of `tests/unit/tenancy/test_tenant_dump.py` (`test_a_budget_that_holds_every_member_and_its_block_restores_and_one_byte_less_refuses`, `test_many_small_blobs_are_charged_with_their_padding`, `test_a_blob_that_overflows_the_budget_is_refused_and_leaves_nothing`, `test_the_gzip_stream_after_the_end_marker_is_bounded_by_the_budget`).
  - Keep: the message text character for character (RISK-3).
  - Done when: `test_tenant_dump.py` is green and the text has one source.

- [x] 1.10 Give `tenant_archive`'s interface public names · [D-10](design.md#d-10) · #1057 R-32 · small 60
  - Files: `rdf_persistence/tenancy/services/tenant_archive.py`, `rdf_persistence/tenancy/services/tenant_dump.py`, `tests/unit/testkit/test_model_guard.py`
  - Steps: after 1.9, rename the 13 names of the D-10 table (Serena rename or Edit, never `sed -i`), in both modules; update the two `HAND_WRITTEN` entries. Pinned by `test_tenant_dump.py` and `test_model_guard.py`.
  - Keep: `_read`, `_blobs`, `_block_cost`, `_check_key`, `_finish`, `_DAMAGED`, `_DONE` private; `ALLOWED` in `test_removed_keywords_adversarial.py` untouched.
  - Done when: `tenant_dump.py` imports no underscored name from `tenant_archive`, and both test files are green.

- [x] 1.11 Read tenant, principal and guard from the session in the write path · [D-11](design.md#d-11) · INV-1 · INV-2 · #1057 R-20 · small 30
  - Files: `rdf_persistence/api/services/aggregates.py`
  - Steps: after 1.5 and 1.6, drop `tenant` and `principal` from `Aggregates._transformed` and `tenant` and `guard` from `Aggregates._replace_triples`; read `session.tenant`, `session.principal`, `session.guard`; update the callers `create`, `replace` and `_plan`; `_plan` drops its own `principal` and `write_all` stops passing it. Pinned by TC-2.1h, the 1.5 test, `tests/unit/api/test_aggregates_completed.py` and `tests/unit/api/test_aggregates_slots.py`.
  - Keep: the signatures of `_planning_read` and `_completed`; `tenant` and `guard` on `_plan`; no code moved; the file at or under its ceiling of 563 lines.
  - Done when: those four test files are green.

- [x] 1.12 Fix the slot-rules docstring and the `is None` test of the stored graph · [D-11](design.md#d-11) · INV-1 · #1057 R-26 · R-38a · small 4
  - Files: `rdf_persistence/api/services/aggregates.py`, `rdf_persistence/persistence/services/session.py`
  - Steps: after 1.11, in `_replace_triples`'s docstring write "a guard with slot rules always has it"; in `Session.completed` write `old: Graph | None = (stored if stored is not None else await self.stored_graph(iri))[0]`. Pinned by TC-2.1h (`own == 2`) and the 1.5 test.
  - Keep: `session.py` at or under its ceiling of 680 lines.
  - Done when: `test_write_round_trips.py` and `test_aggregates_completed.py` are green.

- [x] 1.13 Drop the `find_checks` re-exports of `aggregate_validators` · [D-12](design.md#d-12) · #692 S11 · small 10
  - Files: `rdf_persistence/collaboration/services/aggregate_validators.py`, `tests/unit/collaboration/test_aggregate_validators.py`, `tests/unit/collaboration/test_find_adversarial.py`
  - Steps: first search `rdf_persistence/`, `tests/`, `docs/` and `examples/` for importers of `_adapter`, `checked_find_values` and `find_items` from `aggregate_validators`; repoint the two tests to `rdf_persistence.collaboration.services.find_checks`; then remove the two unused re-exports and make `find_items` a plain import, as D-12 says. If `split-the-themes` task 4.2 has landed, skip what it did (RISK-2).
  - Keep: `refuse_values_not_of_the_slot` and `find_items` imported in `aggregate_validators.py`.
  - Done when: both tests are green and the search finds no importer of the removed names.

- [x] 1.14 Close the stage (lead) · DEC-8 · [D-1](design.md#d-1)
  - Files: none of code; the issues and, if the owner agrees (design, Open questions 4), one CHANGELOG *Unreleased* *Changed* line for DEC-7.
  - Steps: after the last code edit, reindex (slot granted) and `detect_changes`; `make check-all` once (no adapter changed, so no `make test-containers`); check the scenario map rows for the tests of 1.1 to 1.6 and 1.8; review set per `develop/agents.adoc`, the reviewer comparing D-9's text; the PR into `develop`; then the issues per DEC-8: close #692, tick the done items of #1057, #949, #698, which stay open with their left-over and cut items; note on `split-the-themes` task 4.2 that S11 is done (RISK-2).
  - Done when: `make check-all` is green, the PR is merged, #692 is closed.

## Roadmap

One stage, one PR, `**Starts after:** none` (proposal). Same roadmap group as `split-the-themes`,
which runs first; the second to touch `aggregates.py`, `aggregate_validators.py` or
`test_model_guard.py` rebases (RISK-1).

## Verification

- Every task's narrow and task gates green; `make check-all` green at 1.14.
- R-8 seen red with the planted fault (1.4).
- No change to a generated file, an `rp-manifest.json` input, the OpenAPI document or
  `tests/fixtures/public-surface.json`.
- `openspec validate review-floor-sweep-two --strict` passes.
