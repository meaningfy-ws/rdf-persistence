# Hand-over: split-the-api-kit, after stage 2

## Done

Stage 2 (`ServiceKit` a face over eight parts), PR #906 of branch `refactor/split-the-api-kit-2`
(merged by the watch-and-merge command after this note). The first `make check-all` was green on
`e33870a67`. After the fix pass, the quality, architecture, docs and map gates and the unit lane
were green on `e6f8b7ee7`, apart from one flaky test (below); the feature lane and the tests the
fix reaches were run separately. Review L2+L3 and the checker passed; their result lines are in
the PR body.

## Decided since the PLAN

DD-9 to DD-12 and "Stage 2 review, under the floor" (design.md, Delivery decisions). DD-9 records
the stage-start drift: B5's `CallerSessions` stays on the face, and `kit-parts` grew by task.
DD-10 is the `kit_arguments.py` cut. DD-11 closes `aggregates_with`'s session inside `aclose()`.
DD-12 keeps the restore's trust warning on the face and points the delegates to their parts by
full path.

## Open

- B7 collision for stage 3, an owner-approved scope change (typed-ts-client DD-8):
  - B7 adds the LinkML class `PagePosition` (`total`, `limit`, `offset`, `next_cursor`) to
    `rp_persistence_services.yaml`, with `Page is_a: PagePosition`.
  - It changes `openapi.py` `_page_of` and `catalogue_openapi.py` `summary_page_schema`, so
    listing pages become `allOf: [PagePosition]` plus their items, and the golden OpenAPI
    document changes to match.
  - Stage 3 splits `openapi.py`: whichever merges second rebases. If B7 is on develop at stage
    3's start, D-3's `route_docs.page_of` takes B7's body.
- Search stage 1 merged (#904) during stage 2, and stage 2 is rebased on it. It added nothing to
  `kit.py` (its read is on the catalogue), so DD-1 moved nothing. A later search stage that adds
  `ServiceKit.search` or `searches` puts them in `kit_lookup.py` with a delegate on the face
  (DD-1). Stage 3 re-reads the search route and `TenantOpenApi.search` by symbol at its start.
- Flaky test: `tests/unit/testkit/test_test_control_shims.py::test_the_old_name_run_by_name_behaves_as_the_new_one[run_queue-args0]`
  compares `run_queue --workers` from two subprocesses, which changes with the shared machine's
  load (17 against 16 in stage 2's second `make check-all`). It needs `@pytest.mark.quarantine`
  and an issue, which the owner decides.
- Each new module needs a row in `tests/unit/layout_table.py`: brief it in every stage-3 task
  that creates a module.
- A worktree's venv made by `uv run` lacks the extras, so mypy fails on `pydantic_settings`,
  `faststream` and `jinja2`. The lead runs `uv sync --all-extras` in the stage worktree before the
  first brief.
- GitNexus `detect_changes` with `compare` and a `worktree` listed another worktree's files:
  read `git diff --stat` beside it.
- A multi-file `uv run pytest` over a size is refused by the wide-run guard: builders run one
  file per call.
- Stage 5 drift, carried from stage 1's note: D-7's restore row and DEC-15 say
  `require_tenant_restorer` calls `AccessRules.require_tenant_creation`. Since B5,
  `require_tenant_creator` (now `KitAccess.require_tenant_creator`) calls
  `kit.policy.decide_tenant_creation`. Stage 5 follows the policy form, and its delegate goes in
  `kit_access.py` (D-2).
- B7 stage 2 waits for stage 5.

## Next

Stage 3 (the router and its OpenAPI), task 3.1. Read first: tasks.md §3, design.md D-3, D-4,
D-5, D-6 (stage-3 rows), DD-1, DD-5; `tests/unit/api/test_api_parts.py` (stage 3 adds
`route-parts` and `openapi-parts`, whose ignored edges it already checks).

## Prompt

Act as the team lead. Deliver stage 3 of openspec/changes/split-the-api-kit from handover.md.
