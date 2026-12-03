# Hand-over: catalogue-port, after stage 4

## Done
Stage 0 (#675), stage 1 (#707), stage 2 (#718), stage 3 (#720), stage 4 (the lookup across types:
`LookupPlan`, `Catalogue.lookup`, `ServiceKit.lookup`, the `rp-lookup` route; the perf guard; the
docs), merged by the watch-and-merge command after this note. All build tasks (0.1 to 5.6) are done.

## Decided since the PLAN
D-22 to D-49 (design.md, Delivery decisions). Stage 4: D-45 (builders without Serena), D-46
(builders, no tester), D-47 (`LookupPlan.types`; `LookupItem` reuses the slots that carry its wire
keys, so no context term changes), D-48 (the perf guard's numbers: page median about 75 ms against
300 ms, stream about 750 ms against 1,045 ms, its p95 still over DEC-9's 1 s; lookup guard 150 ms ×
1.5), D-49 (the full review: S4-L2-2 fixed, S4-L2-3 to the developer, the rest under the floor).

## Open
- Acceptance 6.1: the first consumer's demo stack runs rdf-persistence 0.22.0, before this change;
  the measurement needs it on a release with stage 4. 6.2 is the developer's sign-off.
- S4-L2-3: the compact half of "the IRI in full or compact" has no end-to-end test (no toy prefix
  covers the test base); the developer decides: reword the scenario or add a prefix later.
- Releases 0.26.0 (stages 1 and 2) and 0.27.0 (stage 3) went out from `develop` before stage 4
  (DEC-11); the developer is told.
- D-42 (the tenant listing answers 406 when `Accept` admits neither JSON nor JSON-LD) is the lead's
  decision; the developer may overrule it. At archive: sync `rp-service-api`'s tenant listing text
  with it (S3-3).
- Pre-existing: #729 (POST reviews contract case); the live Zitadel test's disabled-account state
  (`test_zitadel.py`) failed once in stage 4's `make test-containers` and passed alone right after (a flake of the live
  container; no issue filed yet).
- Follow-ups in tasks.md §7: 7.1 to 7.5 (drafts and asks), 7.7 to 7.11.

## Next
Close the change: acceptance (6.1, 6.2), archive and sync the specs (with D-42's text), mark the row
in `openspec/changes/README.md` delivered, reconcile proposal.md (P-0004), close #647 and #493,
draft the replies of 7.1 and 7.2 and EPIC B `search-index` (7.3) for the developer.

## Prompt
Act as the team lead. Close openspec/changes/catalogue-port from handover.md (after stage 4): the
acceptance, the archive and the follow-ups, in the worktree .worktrees/catalogue-port.
