# Hand-over: split-the-api-kit, after stage 3

## Done

Stage 3 (the router and its OpenAPI split by route family), PR #916 of branch
`refactor/split-the-api-kit-3`, rebased on develop `34d5792fc`. `make check-all` was green on
`2bdf4ef50` (unit 11,893, feature 404, generator 2,907; coverage 96.54 %, 77.31 %, 97.47 %).
Review L2+L3: no Critical; W1 (changelog gaps) corrected in the lead's own entry, S1 to S4 under
the floor with a todo each. Checker: pass. Result lines are in the PR body.

- `openapi.py` (74 lines) is a face over `route_docs`, `route_doc_constants`, `tenant_openapi`,
  `aggregate_openapi`, `filter_openapi`, `openapi_components`.
- `router.py` (110 lines) is a face over `route_assembly`, `aggregate_routes`, `tenant_routes`,
  `document_api`, `transaction_routes`, `reach_api`, `workflow_routes`, `reach_queries`.
- `.importlinter`: `openapi-parts` and `route-parts` (D-4's final order, two TYPE_CHECKING edges).
- The move and transaction operations carry F-P1B-011's sentence (task 3.5); the golden OpenAPI
  document gained exactly those two lines.
- Task 3.6: `inputs/consumer-routes.md`.

## Decided since the PLAN

DD-13 to DD-17 (design.md, Delivery decisions). DD-13: the stage-start drift and how B7
(`PagePosition` pages, kept), search (stage 2 not built) and B5 fold in. DD-14: `route_doc_constants`
(D-3's fallback ran) and `filter_openapi` (no fallback in D-3; `aggregate_openapi` measured 313).
DD-15: `REFERRERS_REFUSAL` sits in `reach_queries`. DD-16 and DD-17: `TenantApi`'s temporary root
wiring in 3.3, undone in 3.4; `TransactionHandler`; `router.py`'s unused logger dropped. "Stage 3
review" records the findings under the floor.

## Open

- **Search stage 2 builds in this stage's modules (DD-1, DD-13).** Its REST route goes beside
  lookup in `catalogue_routes.py` (or a route module of `route-parts` if it is mounted by
  `route_assembly`), and its operation doc is `TenantOpenApi.search` in `tenant_openapi.py`
  (198 lines; at most 300). Shared OpenAPI fragments come from `route_docs` /
  `route_doc_constants` by their public names. The kit call goes in `kit_lookup.py` with a
  delegate on the face (stage 2's note).
- **The consumer's `assignees` collision (task 3.6, DEC-12).** The first consumer serves
  `PUT /projects/{t}/conceptual-mappings/{cm_id}/assignees` itself; stage 4's `assignees` family
  mounts the same method and path for `ConceptualMapping` (assignable workflow), so
  `install_service` refuses at start-up. The consumer declines the family (`declined_routes`, task
  4.1) or drops its route in its own change naming this change id. The question went to the owner
  with stage 3's PR text (#916). If no answer is recorded in `design.md`, ask it again before task
  4.1's brief: it does not change 4.1's code (the toolkit's path does not move), only what the
  consumer's change does.
- Each new module needs a row in `tests/unit/layout_table.py`; a new marked test needs
  `make scenario-map` in the same task (3.5's builder skipped it and `make check-all` stopped at
  `check-map`: brief it explicitly).
- GitNexus: the worktree has its own index; query it by the worktree's path (the name
  `rdf-persistence` reads the main checkout's). `detect_changes` with `compare` against develop
  rates a move "critical" (every moved symbol counts as changed): read the files it lists beside
  `git diff --stat`.
- `tests/unit/api/test_openapi.py` holds 415+ tests: a single-file run needs `RP_WIDE_RUN=1`
  (`develop/testing.adoc:327`).
- Carried from stage 2: the flaky `tests/unit/testkit/test_test_control_shims.py::test_the_old_name_run_by_name_behaves_as_the_new_one[run_queue-args0]`
  (quarantine and an issue, the owner decides); stage 5's restore follows
  `policy.decide_tenant_creation` and its delegate goes in `kit_access.py` (D-2); B7 stage 2
  waits for stage 5.

## Next

Stage 4 (threads, comments, assignees), task 4.1. Read first: tasks.md § 4, design.md D-4
(`toolkit-route-modules`), D-5, D-7 (the `comments` and `assignees` rows), D-12, DD-13 to DD-17,
`inputs/consumer-routes.md`. New route modules sit in `route-parts` and are mounted by
`route_assembly.build_router`; their operation docs build on `route_docs` and the OpenAPI parts.

## Prompt

Act as the team lead. Deliver stage 4 of openspec/changes/split-the-api-kit from handover.md.
