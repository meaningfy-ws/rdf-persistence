# Hand-over: search-in-list-screens, stage 1 closed, the close is next

## Done

Stage 1 "the `q`/`q_in` listing filter" (tasks 1.1 to 1.7, the only build stage) on
`feat/search-in-list-screens-1`, PR #1123 (merged by the merge command after this note).

- 1.1 `match_text`, `match_slots` on `ListRequest` and `match_any` on `ListPlan`. 1.2 `q` and `q_in`
  read from the query string, and the reserved-name warning. 1.3 `text_match.py` (one
  `FILTER EXISTS` with an escaped literal), the guard and the cursor fingerprint. 1.4 routes and
  OpenAPI (`text_match_openapi.py`). 1.5 Fuseki and cost tests. 1.6 docs (`#list-screen`,
  `http-api.adoc`, `questions.adoc`). 1.7 CHANGELOG, scenario map.
- Cost: `q` median 643.9 ms, p95 886.5 ms against `label~` 614.4 ms, p95 930.2 ms: ratio 1.05, under
  the 2x bound of RISK-1.
- Review (single pass): no Critical, no Major, two Minor under the floor (the `q_in` enum can list a
  language-string slot the server refuses, as `~` does; the perf stream test is red on a loaded
  machine, a route this change does not touch). Adversarial tester (security surface): 122 attack
  cases passed, no finding; the files were not kept.
- Gates on `59d990f`: `make check-all` passed; `make test-containers` passed (495). `make test-perf`
  exits 2 only on `test_the_stream_of_all_1226_has_a_median_within_the_budget` (1570 ms against 1045,
  untouched route, loaded machine).

## Decided since the PLAN

Two delivery decisions (`evidence/decisions-log.md`, Delivery decisions): three anchors moved, and the
two HIGH impact lines accepted.

## Open

none

## Next

Acceptance, the close of `search-in-list-screens`: the acceptance report (`evidence/acceptance-report.md`)
against `proposal.md`, one session; then, when every criterion reads pass (the standing acceptance),
`evidence/acceptance.md`, the docs stage if owed, the archive and the close-out, one step per session.
Answer #992 with the link to `#list-screen` and #880 with the release (a release is never part of the
close: say it is in the next release). Read first: `proposal.md`, the spec delta under `specs/`,
`evidence/decisions-log.md`, `design.md`.

## Prompt

On `feat/search-in-list-screens-1`: start on sonnet. Act as the team lead. Close `search-in-list-screens`
from `openspec/changes/search-in-list-screens/handover.md`.
