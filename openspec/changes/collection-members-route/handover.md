# Hand-over: collection-members-route, after stage 1

## Done
Stage 1 (the only stage), PR #490, merged by the lead under the developer's grant (D-6) after this
note.

## Decided since the PLAN
D-1 to D-12 (design.md, Delivery decisions).

## Open
- Follow-ups: #493 (one query for a page's graphs, RISK-1), #494 (required paging and head slots,
  one paging-only parse), #497 (typed items in the OpenAPI document, RISK-5).
- MWB2 `v2-03-collection-nesting`: remove the strict xfail on
  `test_reading_deeply_lists_the_files_of_both` after the release that carries this, and run
  `make generate` on the toolkit upgrade (`evidence/mwb2-xfail.md`).
- `listing-curie-filter` merges after this and rebases (RISK-3): regenerate the goldens and
  manifests, never hand-merge them.
- Repository rules met friction in this session: the shared test queue stopped builders' gates at
  the 30-minute background limit (D-8); Serena could not activate the worktree (D-1).

## Next
None: the change is archived after the merge.

## Prompt
None: the epic is closed.
