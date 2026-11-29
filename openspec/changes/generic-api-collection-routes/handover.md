# Hand-over: generic-api-collection-routes, after stage 1

## Done
Stage 1 (#494, #486, #488), PR #513 (merged after this note). Stage 2 (#487) is built in the
same session on `feat/generic-api-collection-routes-stage-2` and rebases on this merge.

## Decided since the PLAN
D-1 to D-11, and the stage-1 challenge record (design.md, `## Delivery decisions`).

## Open
- L3-5 (under the floor): DEC-13's service-written check sits in the router, not in
  `Collaboration.delete_cascade`, so a Python call to `delete_cascade` deletes service-written
  members, and the router checks the readable members only. A PD-7 change for the developer.
- Cold reader, `howto/reference-collections.adoc#cascade-over-http`: assumes the reader knows
  `delete_cascade`, `max_roots` and `ReferenceCollection` ("what is said above holds"); the
  examples omit the auth header and where the `If-Match` value comes from (a GET first). The
  `howto/reverse-references.adoc#over-http` section uses `collab.referrers` without introducing
  `collab`. For the docs stage.
- `assert_problem` in `tests/toy_service.py` cannot validate an `in-use` body (`Problem` forbids
  the extra fields); tests use `InUseProblem.model_validate` instead.

## Next
Stage 2, task 2.8 (2.1 to 2.7 built). Read first: tasks.md §2, design.md PD-10 to PD-15.

## Prompt
Act as the team lead. Finish stage 2 of openspec/changes/generic-api-collection-routes from
handover.md: rebase `feat/generic-api-collection-routes-stage-2` on develop, then task 2.8.
