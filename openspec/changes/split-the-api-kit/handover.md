# Hand-over: split-the-api-kit, after stage 4

## Done

Stage 4 (threads, comments, assignees over REST, and `declined_routes`), this hand-over's PR, branch
`refactor/split-the-api-kit-4`, rebased on develop `f43061bc4` (after 0.37.0 and
fine-grained-access stage 1). `make check-all` was green on `1029afcd7` (unit 12,203, feature 452,
generator 2,910, client 6; coverage 96.62 %, 77.73 %, 97.45 %); the unit lane's one failure, the
size ceiling of `service.py` now under 300 lines, was fixed by the lead and the lanes after it ran
once. Review L2+L3 and L1 (the security lens): no Critical; three findings
re-labelled Critical and fixed in one pass (F1 to F3, DD-22); the rest under the floor with a
todo each. Checker: pass, no finding. The owner confirmed D-7 for
the assignment history (L1 W2, 2026-12-07). Result lines are in the PR body.

- `install_service(..., declined_routes=...)` takes `comments`, `assignees`, `files`,
  `tenant-dump` (`route_assembly.FAMILIES`, `checked_families`). The shadowed-route check moved to
  `route_assembly.refuse_shadowed`; its `declined_routes` hint keys on a route's last segment
  (`route_assembly._FAMILY_SEGMENTS`: `comments`, `assignees`, `assignments`, `dump`, `restore`).
  `service.py` is 293 lines.
- `thread_routes.py` (`GET`/`POST {member}/comments`), mounted by `route_assembly.build_router`;
  `assignee_routes.py` (`PUT {member}/assignees`, `GET {member}/assignments`), mounted by
  `aggregate_routes.add_aggregate_routes`. Bodies `CommentRequest`, `ThreadPage`,
  `AssigneesRequest` (`assigned_to` required, DD-22), `AssignmentPage`.
- `api/services/paging.py` re-exports `page_request` (DD-20). `.importlinter`
  `toolkit-route-modules` holds `thread_routes` and `assignee_routes`, `allow_indirect_imports =
  True`; `route-parts` gained both, each with an ignored `TYPE_CHECKING` edge to `document_api`.
- `tests/unit/api/test_route_modules_reach.py` reads the contract's sources from `.importlinter`.
- Docs: `howto/serve-collaboration-routes.adoc` (comments, assignees, decline);
  `reference/http-api.adoc#routes`; `architecture/api.adoc`.

## Decided since the PLAN

DD-19 to DD-22 and "Stage 4 review" (design.md, Delivery decisions). DD-19: how the stage was
built (parallel worktrees; the contract grows by task because import-linter refuses a missing
source module; TC-4.1c in 4.2). DD-20: the paging re-export. DD-21: an author outside the audience
gets the comment as sent; both comment routes check the route's class. DD-22: `assigned_to`
required.

## Open

- **Owner decision for stage 5 (2026-12-06, relayed by the coordinator under P-0061, owner's
  words: "I agree with your recommendations"):** stage 5 also takes three consumer issues, all in
  the `ServiceKit` face or the route mounting, folded in at stage start as a delivery decision:
  - #788: mount a fixed sub-path ahead of a class segment's `{id}` route;
  - #888: let a caller of `kit.aggregates_with` stop early and close its read session (DD-11
    closes it in `aclose()` today);
  - #759: a public in-process write that runs the write transformers.
- **Stage 5's routes and the decline.** `files` and `tenant-dump` are accepted names that mount
  nothing yet. Stage 5 mounts `file_routes` and `tenant_dump_routes` only when their family is not
  declined, adds them to `toolkit-route-modules` (sources) and `route-parts`, adds the file routes'
  last segments to `_FAMILY_SEGMENTS` (L1 S2), and `test_route_modules_reach.py` picks them up
  from `.importlinter` with no change. Route modules page through `api.services.paging`.
- **For B7 stage 2b, task 2.6 (the service cursor-pages full listings).** Stage 4 did not touch
  the listing or the cursor. The listing route is `aggregate_routes.add_aggregate_routes`'s
  `listing` → `DocumentApi.listing` (`api/entrypoints/document_api.py`, ≈ line 100); its summary
  branch (`fields=`) is `catalogue_routes.summary_listing` (≈ line 106), which alone calls
  `persistence/services/cursor.py` `next_cursor`; the cursor is parsed by
  `persistence/services/list_parameters.py` `_cursor` (`http_list_request`). Stage 5 records
  again if it moves any of them.
- **Under the floor, with todos in tasks.md "Open issues":** one mount site for the member route modules and public `DocumentApi`
  members (L3 S3, S4); a bad-query case for `GET …/comments` and a type guard on
  `declined_routes` (L2 S5, L1 S3); `component_roots` per mounted family; a stable blank-node
  order in the generated `shapes.ttl`.
- **Rebase on generated files:** the no-shell-edits hook refuses `git checkout --ours`; delete the
  conflicted `rp-manifest.json` files and run `make generate`, which rewrites `shapes.ttl` and the
  rest from the sources (P-0003). Rebase one branch onto another with `git rebase --onto <new>
  <old-base>` when the old base was itself rebased.
- Carried: the flaky `tests/unit/testkit/test_test_control_shims.py::test_the_old_name_run_by_name_behaves_as_the_new_one[run_queue-args0]`
  (quarantine and an issue, the owner decides); stage 5's restore follows
  `policy.decide_tenant_creation` and its delegate goes in `kit_access.py` (D-2); B7 stage 2b
  waits for stage 5; each new module needs a `tests/unit/layout_table.py` row and a new marked
  test `make scenario-map` in its task; `tests/unit/api/test_openapi.py` needs `RP_WIDE_RUN=1`;
  the served OpenAPI golden is `make refresh-served-golden` (there is no
  `refresh-openapi-snapshot`); compare it as JSON data, since its key order makes the git diff
  large.

## Next

Stage 5 (file content, tenant dump and restore), task 5.1. Read first: tasks.md § 5, design.md D-7
(the `files` and `tenant-dump` rows), D-9, D-10, D-11, DD-19 to DD-22, and the three consumer
issues above (#788, #888, #759). New route modules sit in `route-parts` and
`toolkit-route-modules`, mounted unless declined.

## Prompt

Act as the team lead. Deliver stage 5 of openspec/changes/split-the-api-kit from handover.md.
