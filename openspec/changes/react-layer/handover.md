# Hand-over: react-layer, after stage 3

## Done

Stages 1 to 3: PRs #959, #974 and #1003 (stage 3, the toy's web app on the layer, tasks 3.0 to
3.8). #1003 also carries the epic's full review (L1, L2, L3 single, L4 with L5), its one fix pass
and the checker. Every build box in `tasks.md` is ticked.

The "Owed to stage 3" list of the last note is settled:

- **DD-7's floor** (generated types, the `resources.tsx` split, shared helpers, a stable context,
  the several-value and chip tests): paid in `ee2c3fa3e` (DD-11).
- **The application owns** "Live updates are off", mounting `useLiveRefresh` and the list state in
  the URL: done in the toy app and documented (`howto/react-layer.adoc`;
  `reference/react-layer.adoc`, the table near its end).
- **Stage 2's open issues** (a comment's author and time; the `rp-service-api` scenario for a
  replace that keeps the read-only keys): still open in `tasks.md`, for the archive to place.

## Decided since the PLAN

DD-1 to DD-14 (design.md, Delivery decisions). New in this session: DD-12 C's second path, DD-13
(the owner chose to list a toolkit-written class's tracking in its OpenAPI schema), DD-14 (the
full review: five raised, the rest under the floor).

## Open

- **Acceptance demo:** mandatory (LARGE). Not run yet.
- **Open issues in `tasks.md`** (`## Open issues`): each to be kept, moved to an issue, or dropped
  with its reason before the archive (P-0057, R-0012). The lead's recommendation per item:
  - move to a GitHub issue (work a later change owns): structured per-field problems on a 422;
    `rp-generate --check` and a stray file; the `rp-service-api` replace scenario (DD-8);
    `readShapes` and an expanded `@prefix` term; editing owned parts; an S8 run over a second model
    version; comment audience and references; a comment's author and time (B6); a reference's and
    a referrer's label; deprecating the synchronous `ServiceKit.authorise`; a file's content in
    `ResourceDetail`; a hook for the typed client and an invalidate helper; a workflow state's
    label; whether the query keys are public API; one warning for an unknown viewer name; the moves
    panel when no move is served; bulk actions and sorting; React 18.3; naming each Vitest-proved
    scenario on its own test (DD-14); one reader of an aggregate's relations (DD-14); the
    relations read for `read` at the gate, a write's invalidation breadth, the picker's debounce,
    the live refresh's retry, the copied refusal and Reload, the small robustness items (all
    DD-14); the how-to on its own (the checker's cold read);
  - keep as the owner of another EPIC's check: S7 over MCP (B8, DD-1); the tutorial (B17, G2);
  - drop: none.
- **Rules:** no repository rule conflicted with session hygiene in this stage. The session
  coordinator was gone before the merge; the owner chose that the lead merges #1003 (2026-12-08).

## Next

The close of the EPIC, in this order (`epic-delivery`, *After the last build stage*):

1. **Acceptance demo** with the developer: run the six journeys of `tests/integration/ui/` in the
   app against the EPIC's success measure (proposal.md), and show the ledger
   (`evidence/story-ledger.md`); record the verdict, what was shown and the date in
   `evidence/acceptance.md`. A rejection is a decision in `design.md` and a fix stage.
2. **Docs stage:** the lead decides at accept. Task 3.7 wrote the reference and the how-to; DD-14
   and the checker corrected them. Recommendation: "no docs owed" in `evidence/docs-owed.md`, the
   how-to's gaps for a project started from nothing staying an open issue, unless the demo shows
   more.
3. **Open issues:** place each as recommended above (file the issues, link them in `tasks.md`).
4. **Archive** per `spec-stewardship`: `openspec validate react-layer --strict`, sync the specs
   (`rp-react-layer` ADDED, `rp-generation` and `rp-service-api` deltas), archive. The ledger test
   finds the ledger under `changes/archive/*-react-layer/` after the move.

Read first: `proposal.md` (success measure), `evidence/story-ledger.md`, `tasks.md` Open issues,
`design.md` DD-12 to DD-14.

## Prompt

Act as the team lead. Close the EPIC openspec/changes/react-layer in rdf-persistence from
handover.md: the acceptance demo with me, the docs decision, the open issues placed, then the
archive, with epic-delivery and spec-stewardship.
