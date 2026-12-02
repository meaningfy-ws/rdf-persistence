# Hand-over: workflow-route-control, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.4), the only stage. PR into `develop`, rebased on `catalogue-port`
stage 1 (#707); the developer merges.

## Decided since the PLAN
D-3 (design.md, Delivery decisions).

## Open
- Task 2.1: open the issue for `tests/unit/api/test_comment_routes_adversarial.py:57` (a check that
  cannot fail on FastAPI 0.162).
- Tell mapping-workbench-v2 (#662's consumer) that `declined_moves`, naming its class, unblocks its
  upgrade; its own change names this one (D-12).
- Task 2.2: the contract test `test_every_json_body_is_valid_against_its_schema[POST
  /libraries/{t}/reviews]` failed once in the stage's second `make check-all` (passes alone): the
  201 body holds an `Invalidation` with an `id` its schema forbids. Not caused by this change.
- After the merge: acceptance (offer the demo: E1 and E5 on the toy service), mark README row 39
  delivered, archive with `spec-stewardship` (sync the `rp-service-api` delta).

## Next
Close the EPIC: acceptance, then archive. Read first: `tasks.md` §2, `design.md` D-1 and D-3,
`specs/rp-service-api/spec.md`.

## Prompt
Act as the team lead. Close openspec/changes/workflow-route-control from handover.md: acceptance,
task 2.1, README row 39, archive.
