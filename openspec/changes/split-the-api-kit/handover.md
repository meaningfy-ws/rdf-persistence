# Hand-over: split-the-api-kit, stage 5 in its PR, before the archive

## Done

Stages 1 to 5 built. Stage 5 (tasks 5.1 to 5.9; #759, #788, #888 folded in, DD-23) is in the PR
`feat: serve file content and tenant dump and restore over REST` (#943), branch
`refactor/split-the-api-kit-5`, rebased on develop `b613ccd0f` (#941 merged first; its removal of
`ServiceKit.rules` needed nothing here). Second full pass on `d437cf074`: `make check-all` exit 0,
`make test-containers` 444 passed, `make check-map CHANGE=split-the-api-kit` exit 0 after the
served golden-file test was marked with the ADDED scenario "the split leaves the REST contract
unchanged" (no test carried it). Review set, fix pass and check: design.md "Stage 5 review",
DD-26, DD-27. The coordinator merges the PR under the owner's standing consent (P-0061).

## Open

- **Task 6.1 (the lead, through the owner; nothing sent without consent):** the consumer trace:
  the moved deep paths, the new families and `declined_routes`, the routes of
  `inputs/consumer-routes.md` (task 3.6), this change id to name (D-12).
- **The archive** (`spec-stewardship`): sync the deltas in `specs/` into `openspec/specs/`, `make
  check-map CHANGE=split-the-api-kit`, `openspec validate split-the-api-kit --strict`, tick or
  strike every box (P-0057); the "Open issues" todos stay in tasks.md and move to the backlog
  where they need a change of their own. A docs and archive PR merges at once (P-0058).
- **For B7 stage 2b, task 2.6 (it may start now that stage 5 is merged):** stage 5 moved none of
  the listing or cursor code (checker, confirmed at `30f62182c`; unchanged by the rebase): the
  listing route is `aggregate_routes.add_aggregate_routes`'s `listing` → `DocumentApi.listing`
  (`api/entrypoints/document_api.py` ≈ 100); its summary branch is
  `catalogue_routes.summary_listing` (≈ 106), which alone calls `persistence/services/cursor.py`
  `next_cursor`; the cursor is parsed by `persistence/services/list_parameters.py` `_cursor`.
  B11 stage 2 also waits only on this merge.
- Carried, for the owner: the flaky `test_test_control_shims.py::…[run_queue-args0]` (quarantine
  or not); `data-flows.adoc` and `access.adoc` were checked in the parts this stage changed only
  (`:page-checked:` not moved).

## Next

Once the coordinator reports the merge: task 6.1, then the archive. Read first: tasks.md § 6 and
"Open issues", design.md "Stage 5 review".

## Prompt

Act as the team lead. Close openspec/changes/split-the-api-kit from handover.md: task 6.1 (the
consumer trace, through the owner), then the archive.
