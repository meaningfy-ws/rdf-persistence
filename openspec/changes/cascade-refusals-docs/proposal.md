<!-- Parents: issue #572 (guard-hardening follow-up: the cascade's refusals in the
     reference-collections how-to); the archived change guard-hardening (design.md, Stage 1
     challenge, Full review D-10 "under the floor"); requirement rp-reference-collections
     "Deleting a collection keeps its members unless a cascade is asked for". -->

# EPIC: the how-to answers which refusals a cascade gives, in which order, and what is deleted

## Appetite

**SMALL.** One docs page restructured around one ordered table, one spec requirement reworded, and
three small code items in two library files and two test files. No new concept, no behaviour
change.

## Why

A cold reader of `howto/reference-collections.adoc` (guard-hardening stage 1) could not answer
"which refusals can a cascade give, in which order, and what is deleted?" from the page alone
(#572, eight gaps). The page lists the errors unordered, ties few to an HTTP status, calls the
root limit "500" where it is a setting, says a gone member "is skipped" in one place and "skipped
or a `Conflict`" in another, and uses six terms before it explains them. Guard-hardening also left
three code items under the floor: an error-matrix row with no test, a `_require_` method that
returns data, and a CHANGELOG entry in the wrong section with a `RuntimeError` text that omits the
test-side way out.

## Solution outline

- **One ordered refusal table** in *Delete a collection*: each check in the order
  `ReferenceCollections.delete_cascade` runs it, the error, when, and the HTTP answer (DEC-6). The
  HTTP section states the route's own checks that come first (`cascade`, `If-Match`). The answer
  key, with file and line for each row, is `design.md` D-1 and D-2.
- **What is deleted, and a member that goes meanwhile**: the three moments (DEC-1), stated once
  and cited by the HTTP section; the spec says the same (DEC-7).
- **The root limit** is `max_roots` of the toolkit's `limits` settings, 500 by default, the same
  limit a unit of work's commit uses; what it counts (D-3).
- **The 403 over HTTP carries no names** (DEC-2).
- **Each term explained or linked at first use** (D-4).
- **Code**: a test for the untested row that also fails if the cascade's `_rely_on` loop is
  deleted (DEC-3); `_require_nested_alike` renamed (DEC-4); the #533 entry moved (DEC-5); the
  `RuntimeError` text gains the test-side way out (D-5).

Outcome: a cold reader answers the issue's question and each of the six gap questions from the
page alone (task 1.5); every row of guard-hardening's error matrix has a test.

## Key decisions

Each was put to the owner as one question round (`inputs/qa.md`) with options; the owner accepted
all seven as recommended on 2026-11-30 (`inputs/qa.md`, *The owner's answers*).

- **DEC-1**: A member removed by another writer during a cascade is skipped when it went before the
  cascade read it, and refuses the cascade with a `Conflict` naming it when it went after; the code
  is right, the docs and the spec are fixed — the commit is one guarded request and a removal is a
  change like any other; rejected: skipping a member removed after its read (a second request,
  against all-or-nothing).
- **DEC-2**: The cascade's 403 over HTTP stays without `detail`; the page says the names reach only
  a Python caller — the problem policy sends `detail` only where it tells the caller what to fix,
  for every route; rejected: a `detail` on this route's 403 (a policy change in `problems.py`).
- **DEC-3**: The untested row gets a behaviour test that also records what `Transaction._rely_on`
  receives — the loop is unobservable by behaviour alone; rejected: behaviour only (still passes
  with the loop deleted); deleting the loop (reverses guard-hardening's DEC-2).
- **DEC-4**: `_require_nested_alike` becomes `_alike_nested_versions` — it returns data; rejected:
  a split into a check and a read (two reads); keeping the name with a comment.
- **DEC-5**: The #533 entry moves to `### Changed` of *Unreleased* — a behaviour change, not a
  defect fixed; rejected: `### ⚠ BREAKING` (no signature changes), leaving it under `Fixed`.
- **DEC-6**: The HTTP status of each refusal is a column of the how-to's ordered table — one table
  answers the issue's question; rejected: a section of `reference/http-api.adoc` (edited by
  `toy-service-without-workarounds`).
- **DEC-7**: The spec requirement states the moments of DEC-1 with two scenarios — the spec has the
  same vague wording; rejected: docs only.

## Rabbit-holes

- Rewriting the whole how-to: only *Deep reads* (one sentence), *Delete a collection*, *Delete with
  its members over HTTP* and *Limits* (one bullet) change.
- Proving the HTTP statuses by new route tests for each row: the mapping is `problems.py`'s,
  covered by its own tests; the 403 without names is pinned already
  (`tests/unit/api/test_cascade_delete_route.py` l.88-98).
- Chasing every stale line of the CHANGELOG's *Unreleased* (it still holds work released up to
  0.22.0): out of scope, reported to the owner.

## No-gos

- No behaviour change of the cascade, the route or the problem mapping.
- No edit to `rdf_persistence/api/entrypoints/router.py`, `problems.py`, the API schema, the
  generated API module or `reference/http-api.adoc` (the files of
  `toy-service-without-workarounds`).
- No new error class, no new setting, no `make generate`.
- No removal of the cascade's `_rely_on` loop (guard-hardening DEC-2 stands).

---

## What Changes

- `docs/modules/ROOT/pages/howto/reference-collections.adoc`: the ordered refusal table with an
  HTTP column; the moments of a gone member; `max_roots`; the 403; terms explained at first use.
- `openspec/specs/rp-reference-collections/spec.md` (by delta): the cascade requirement's moments,
  two scenarios.
- `rdf_persistence/collaboration/services/reference_collections.py`: the rename (DEC-4).
- `rdf_persistence/persistence/services/session.py`: the `RuntimeError` text of
  `_unwired_absence_guard` (D-5).
- Tests: `tests/unit/collaboration/test_collaboration_cascade.py` (T1, T2),
  `tests/unit/persistence/test_session_absence_guard.py` (T3); `tests/audit/scenario-map.csv`.
- `CHANGELOG.md` *Unreleased*: the #533 entry moved; one line for the docs.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-reference-collections`: the cascade requirement states when a member removed meanwhile is
  skipped and when it refuses the cascade (wording; no behaviour change).

## Impact

- Code: one private method renamed, one error text extended; no public API changes.
- Docs: one how-to page. Consumers: none.

## Delivered

Reconciled by the lead before the merge (P-0004). One stage, PR #616.

| Shaped | Delivered |
|---|---|
| The ordered refusal table with an HTTP column (DEC-6) | As shaped: 15 steps, the two skips as notes under the table |
| What is deleted, a member removed meanwhile (DEC-1) | As shaped, with the deciding moment named: when the cascade adds the member's removal to the request (D-9, from the cold read) |
| The route's own order (D-2) | A single `If-Match` tag is not compared before the cascade; only a list or weak tags are (D-7) |
| `max_roots` (D-3), the 403 without names (DEC-2), terms at first use (D-4) | As shaped; also which answers carry a `detail`, and the stale stored-file bullets removed (step 11 refuses a stored file) |
| The spec requirement with two scenarios (DEC-7) | As shaped, worded with D-9's moment |
| T1 with the `_rely_on` record (DEC-3), T2 (DEC-1), T3 (D-5) | As shaped; the mutation proved T1. An older test that repeated T2 was dropped (D-10): the error-matrix row was tested after all |
| The rename (DEC-4), the #533 entry moved (DEC-5) | As shaped |

What Changes, Capabilities and Impact hold as written, plus
`tests/unit/collaboration/test_collaboration_collections_adversarial.py` (one test removed, D-10).
Not delivered: nothing. The review's findings under the floor are in `design.md` and #608.
