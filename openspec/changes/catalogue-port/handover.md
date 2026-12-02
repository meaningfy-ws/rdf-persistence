# Hand-over: catalogue-port, after stage 2

## Done
Stage 0 (#675), stage 1 (#707), stage 2 (the marks, summary listings, `fields=`, the summary
contract), PR #718 (merged by the watch-and-merge command after this note).

## Decided since the PLAN
D-22 to D-39 (design.md, Delivery decisions). Stage 2: D-35 (builders, no tester), D-36 (the
developer: a language-string label slot is shown first; `Term` has `term_labels`), D-37 (#715),
D-38 (summary frame cached on first use), D-39 (review findings).

## Open
- No release from `develop` until stage 4 merges (DEC-11, task 0.3; the developer is told).
- Follow-ups in tasks.md §7: 7.7 (inject the port, S1-4, S2-6), 7.8 (rdflib's unbound group in
  other grouped sub-selects, S2-5). Under the floor from stage 1: S1-7, S1-8, S1-9 (task 5.6),
  S1-11.
- Stage 3 adds `cursor` (still refused with 400) and `next_cursor` on `<Class>SummaryPage`, and
  the `cursor` parameter component (D-30).
- Stage 4's lookup query groups by root: it needs `HAVING (BOUND(?root))` (S2-5).
- GitNexus: rebuild with `gitnexus clean --force` and a forced analyze at stage start (D-29, D-35).
- Skillery: `meaningfy-code-review`'s reviewer needs a `D-n` for a repository rule's review set
  (D-32); worth a `skillery-feedback` issue.

## Next
Stage 3, task 4.1 (then 4.2 to 4.6). Branch `feat/catalogue-port-3` from `develop`. Read first:
tasks.md §4, design.md D-10 to D-13, D-30, D-38, D-39, the cursor and stream examples, the error
matrix, RISK-4, RISK-5, RISK-9; specs/rp-service-api (cursor, NDJSON), specs/rp-catalogue (cursor
walk, stream). 4.1 is [manifest].

## Prompt
Act as the team lead. Deliver stage 3 of openspec/changes/catalogue-port from handover.md, in the
worktree .worktrees/catalogue-port on a new branch feat/catalogue-port-3 from origin/develop.
