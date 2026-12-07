# Hand-over: listing-queries, stage 2 built, close pending

Stage 1 is merged (#962). Stage 2 (#771) is built, reviewed and checked on
`feat/listing-queries-2` (pushed, worktree `.worktrees/listing-queries-2`, based on `develop`
`b552fd2cf`). Only task 2.4's close remains: it waits for its turn in the merge queue.

## Done in stage 2

- **2.0:** anchors re-read, design.md § "Anchors re-read at 2.0" (D-8, D-9); impact at stage
  start, no HIGH or CRITICAL outside the plan.
- **2.1:** `held_by`, `not_held_by`, `held_deep` on `ListRequest`; `plan_held_by`,
  `plan_not_held_by`, `plan_held_deep`, `held_iris`, `excluded_iris` on `ListPlan`; the three
  reserved names and their refusals in `list_parameters.py` (TC-9).
- **2.2:** `Listings.plan` copies the three; `plan_terms` adds `VALUES ?root` / `NOT IN` by addition
  (`term_models_sparql.json` unchanged); the fingerprint takes the three only when set, never the
  resolved IRIs (TC-8, TC-10). D-8: the hop loop moved to `any_of_patterns.nested_hops`;
  `listing.py`'s ceiling lowered 334 → 331.
- **2.3:** `api/entrypoints/listing_membership.held_plan` (Gate, `kit.authorise` read,
  `Collaboration.members`), called in `DocumentApi.listing` after the plan; OpenAPI parameters when
  a served class is a collection; served goldens refreshed (TC-11, TC-12).
- **2.4 so far:** TC-13's membership part on Fuseki, 27 tests green. RISK-1 timing, 1,000 books, 50
  per page: `held_iris` median 0.076 s per page (max 0.169 s), `excluded_iris` median 0.137 s
  (max 0.221 s); the query alone, not the membership walk. Docs (`http-api.adoc`,
  `howto/reference-collections.adoc`) and the CHANGELOG `### Added` entry committed.
- **Review:** L1+L2 and L3+L4+L5, no Critical; S2-1 to S2-8 under the floor (design.md § Stage 2
  review). **Checker:** 7 of 7 met; `make check-docs` passed. `openspec validate --strict` valid;
  `make check-map CHANGE=listing-queries` clean.
- **Owner, 2026-12-07:** D-9 confirmed (the scope guard reads no membership slot); the member cap
  is a follow-up, #963.

## Not yet run on this stage

`make check-all`, `make test-containers`, `detect_changes`. Nothing in stage 2 has failed them;
they have not run (P-0050: after the rebase).

## Next: task 2.4's close

The coordinator ("Session coordinator for parallel epics") placed the stage 5th in the merge
queue (after B8, B13, B12, the #933/#938 fixes PR) and sends "you are next" with the `develop`
commit to rebase onto. Then:

1. Rebase onto that commit. A conflicted `rp-manifest.json`: delete it and `make generate`
   (P-0003), never `git checkout --ours`. CHANGELOG under `## [Unreleased]`: keep both sides.
   `make scenario-map`. B13 and B16 touch the listing route and the golden OpenAPI:
   `make refresh-served-golden` and check its diff adds only `held_by`, `not_held_by`, `deep` on
   top of develop.
2. Ask the coordinator for the reindex slot; `make reindex-graph`; GitNexus `detect_changes`
   (`repo` = the worktree path); release the slot.
3. `export TMPDIR=/tmp`; `make check-all` once, in the background (7200000 ms); then
   `make test-containers`; `openspec validate listing-queries --strict`;
   `make check-map CHANGE=listing-queries`.
4. Tick 2.4 (tasks.md and the Roadmap). Every task then is ticked: archive with spec-stewardship.
5. Force-push with lease; PR `feat: filter a listing by the collections that hold it`: Why, What,
   how tested (the timing table and the gate results), `Closes #771`,
   `Refs: listing-queries stage 2`. PR number to the coordinator (it merges; never
   `--delete-branch`); the PR text to the owner.
6. After the merge: comment on #771, #879, #881 with the release that carries them.

## Prompt

Close listing-queries stage 2 (#771) with epic-delivery: start from
openspec/changes/listing-queries/handover.md § Next, in `.worktrees/listing-queries-2`; wait for
the coordinator's "you are next".
