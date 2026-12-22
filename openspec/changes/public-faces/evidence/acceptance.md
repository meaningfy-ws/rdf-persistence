# Acceptance: public-faces

Date: 2026-12-22. Verdict: **accepted**, every criterion passes.

The owner's reply, as relayed to the lead by the coordinating session: "accept public-faces".

What was shown: [`acceptance-report.md`](acceptance-report.md) (PR #1181), its demo run on `develop`
at `87d99454d` with in-memory fake stores, not against a real triple store.

| Criterion | Evidence | Verdict |
|---|---|---|
| No service name importable from the top level | 0 of 21 | pass |
| No test-helper module imports the service kit | `make check-architecture`: 63 rules kept, none broken | pass |
| A first project serves with no roles file and no `rules` | `make check-example`: both examples passed | pass |
| The first tutorial loses its role step | tutorial and example without the role step; default-rules tests: 5 passed | pass |

## Owed before the archive

`make check-map CHANGE=public-faces` fails: the scenario "the testkit and the api" has no marked
test (D-7, #1174 item 7). #946's name-list box is ticked at the archive (DEC-7).
