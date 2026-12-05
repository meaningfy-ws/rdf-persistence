# Acceptance: split-the-session

Appetite LARGE. `epic-delivery` offers the demo "whenever the EPIC delivers or changes a use
case" and makes it mandatory at LARGE; this EPIC changes none. It is a pure split (DEC-4): no
request text, stored triple, exception, message, log record, span or public signature changed,
but DEC-8's optional `catalogue` keyword, which no use case of the service exercises. A demo of
a running service would show exactly what it showed before the change, so there is nothing to
show a person that the gates below do not already prove.

## The skip

- **Who:** the owner, through "yes to all" for the close of `split-the-session` (2026-12-05,
  relayed by the coordinator session; P-0061 covers the close: acceptance, archive and the
  archive PR).
- **Why:** no use case delivered or changed (above); the proof of a pure split is the unchanged
  suite.
- **Date:** 2026-12-05.

## What stands in for the demo

| Proof | Where | Result |
|---|---|---|
| Every existing test passes with only its imports, patch targets or private accessors changed | `make check-all` at each stage's end; last on the rebased `edd9b99f6` | green (unit 11,624, feature 382, generator 2,823); `make check-spec` 44/44 |
| The request reaches a real Fuseki unchanged (RISK-3) | `make test-containers`, stage 4 | 426 passed, 1 load-induced timeout (`test_activity_cost.py`, green alone in 61 s) |
| The public face is unchanged but for DEC-8's keyword | the face test, `tests/unit/persistence/test_session_face.py` | green at every stage |
| One place for B5's check | the scope test, `tests/unit/package/test_session_scope.py` | green |
| Review | the epic's full review set after stage 4 (P-0005) and the checker per stage | 0 critical; stage 4 checker pass, 0 findings |

## Verdict

**Accepted** by the owner on 2026-12-05 ("yes to all" for the close), without a demo, as above.
