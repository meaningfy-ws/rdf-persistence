# Hand-over: catalogue-port, after stage 3

## Done
Stage 0 (#675), stage 1 (#707), stage 2 (#718), stage 3 (the keyset cursor, `next_cursor`, the
NDJSON stream, the cursor's contract), PR #720 (merged by the watch-and-merge command after this
note).

## Decided since the PLAN
D-22 to D-44 (design.md, Delivery decisions). Stage 3: D-40 (builders, tester after 4.1–4.3), D-41
(one message for a cursor of another listing or schema), D-42 (the tenant listing negotiates
`Accept`: 406 when neither JSON nor JSON-LD is admitted; the lead's, the developer may overrule; the
release notes say so), D-43 (tester T3-1, T3-2), D-44 (review S3-1, the stage check's enum scenario,
the relay-timer test fix).

## Open
- No release from `develop` until stage 4 merges (DEC-11, task 0.3). Release 0.26.0 (#712) was cut
  from `develop` with stages 1 and 2 in it; the developer is told.
- Pre-existing contract failure on `develop` (D-44): a review with two invalidations of one entity
  answers each with an `id` its schema forbids; it fails `make check-all` now and then. Issue to file.
- Follow-ups in tasks.md §7: 7.7 (inject the port), 7.8 (rdflib's unbound group elsewhere).
- Stage 4's docs (5.6): `api.adoc:255` still says a listing answers only JSON and JSON-LD (NDJSON
  now, D-13); the stream's OpenAPI lists `limit`/`offset` it refuses (S3-5); S1-9 `data-flows.adoc`.
- At archive: sync `rp-service-api`'s tenant listing text with D-42 (S3-3).
- Stage 4's lookup query groups by root: it needs `HAVING (BOUND(?root))` (S2-5).
- A test that arms a store failure by query count must quiet the event relay's timer (D-44).
- GitNexus: rebuild with `gitnexus clean --force` and a forced analyze at stage start (D-29).
- Skillery: the reviewer needs a `D-n` for a repository rule's review set (D-32).

## Next
Stage 4, tasks 5.1 to 5.6 (lookup across types, the perf guard, docs), then acceptance §6 and the
close (archive, specs, README row, #647 and #493, drafts 7.1–7.3). Branch `feat/catalogue-port-4`
from `develop`. Read first: tasks.md §5–§7, design.md D-14, D-17, D-22, D-24, D-32 (full five-lens
review on stage 4), specs/rp-service-api (lookup), specs/rp-catalogue (lookup). 5.1 is [manifest].

## Prompt
Act as the team lead. Deliver stage 4 of openspec/changes/catalogue-port from handover.md, in the
worktree .worktrees/catalogue-port on a new branch feat/catalogue-port-4 from origin/develop.
