# Acceptance: replace-keeps-its-class

**Status: skipped by the owner, 2026-11-30.** Validation ends with the owner; no agent marks it
done.

## The demo offered (worked examples 1 and 2 of design.md, on the toy service)

1. Store a `SpecialIssue` under `/magazines`; `GET` it: `type: SpecialIssue`, `theme` present.
   `GET /magazines` lists it and counts it.
2. `POST /magazines` with `type: SpecialIssue`: 201, answered as a `SpecialIssue`.
3. `PUT` it with no `type`: 200, still a `SpecialIssue` (#540). With `type: Magazine`: 422.
4. `GET /magazines?theme=snow`, `?absent=theme`, `?sort=theme` on a `SpecialIssue` and a
   `Magazine`: `[m1]`, `[m2]`, `[m2, m1]`.
5. The served OpenAPI: `magazines` bodies `anyOf [Magazine, SpecialIssue]`; `books.ts` ends with
   `export type MagazineFamily = Magazine | SpecialIssue;`.

Each step is also a unit test (T1 to T12, `tests/audit/scenario-map.csv`), green in every
stage's `make check-all`.

## Verdict

Owner, 2026-11-30: skipped. 'no need for demo, enough you see that demo' — the tests above stand
for it.
