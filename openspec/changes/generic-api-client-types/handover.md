# Hand-over: generic-api-client-types, after stage 2

## Done
Stage 1 (#633, `with=label`), PR #659. Stage 2 (#613, `rp_derived`, the `<Class>Write` forms in
the components and TypeScript, the create and replace bodies, the start refusal; BREAKING, DEC-13),
branch `feat/write-forms`, merged by the watch-and-merge command after this note. The full review
over both stages ran once (D-22, D-23: no Critical; five Warnings fixed in one pass, the rest under
the floor); the checker's one finding was fixed. After two rebases onto a moving `develop` (D-24:
#674, #676, #678, #681), `make check-all` and `make check-types` green at `ee536cb55` (10646 unit
and feature, 279 tooling, 2649 generator passed); `make typecheck-ts` and
`make typecheck-openapi-ts` green.

## Decided since the PLAN
D-10 to D-24 (design.md, Delivery decisions); the proposal's *As delivered* table.

## Open (after PR 2 merges)
- Comment #613 (`rp_derived`, the write forms, the start refusal; the PR closes it) and #497 (the
  DEC-9 evidence: the consumer reads member IRIs only; leave it open with its trigger).
- Archive the change (`openspec archive generic-api-client-types --yes`), sync the specs, set row 31
  of `openspec/changes/README.md` to "delivered".
- Draft (not post) the consumer note (D-12; tasks.md Open issues, *Consumer trace*).
- The release (a 0.x minor for the BREAKING write forms, with the CHANGELOG's migration note) is
  the owner's.
- Follow-ups under the floor (D-23): `ToolkitTypescriptGenerator.source_folder` set after
  construction; `"with"` and `["label"]` repeated in `openapi.py`.

## Next
The close: the open list above, in that order, in one session on `develop` after the merge.
