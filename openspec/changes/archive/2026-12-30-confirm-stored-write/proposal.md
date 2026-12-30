# EPIC: a stored write is not answered as failed when its confirmation cannot be read

**Parents:** issue 1324 (the entry on `graphql-rest-coverage` D-30); `openspec/specs/rp-aggregate-store`, "Stale writes are refused"; the owner's "Plan it" of 2026-12-28
**Starts after:** none
**Extends:** `rdf_persistence/persistence/services/commit_request.py` (`CommitRequest.send`, `_confirmed`)

## Why

A commit sends one guarded update request and then reads whether it took effect. When the store
accepts the request and that read fails, the caller gets a store error and takes the write for
failed, although it is stored: over the HTTP API a `PUT` is answered with an error, and the next
`GET` shows the new value and version. A client that sends a create again then has two aggregates.
The fault sits in the one commit path under the HTTP API, GraphQL, MCP and the library, and needs a
store fault at one moment. Issue 1324 lists it for the owner, who said on 2026-12-28: "Plan it".
Building it needs a separate yes.

## Appetite

**SMALL.** One capability, `rp-aggregate-store`, touched in the commit and one error class; the
existing error table and pages are reused. One stage, one pull request.

## Kind

development. Use case: a caller writes while the store fails for a moment. Scenarios:
`features/confirm-stored-write.feature`. No model change; the contract used is the store port's
`StoreUnavailable`. Invariants and error matrix: `design.md`.

## Solution outline

*Confirmation*: the reads a commit makes after its update request, to learn whether it took effect
and, if not, why.

- The commit reads its confirmation a second time when the first reading meets a store fault. A
  fault at one moment then changes nothing for the caller: a stored write is answered as stored, a
  refused one with its conflict.
- When the second reading fails too, the commit raises `CommitUnconfirmed`: the change was sent and
  may be stored. It is a `StoreUnavailable`, so every surface answers it 503 `unavailable` as it
  answers the store fault today, and code that catches `StoreUnavailable` still catches it.
- Such a commit is not handed to the session's hook. If it is stored, its activity is stored with
  it and leaves through the relay on its next round.

## Success measure

Measured: the answer to a write whose update request the store accepted, while the confirming reads
fail. Inputs: the fake store with a fault armed after the update (`FakeStore.after_update`,
`FakeStore.on("query", …)`), over the session and over the HTTP API. Baseline, `develop` 2e0b93906 (the same at 8d6b51b0a):
one failing read gives a store error for a stored write (`inputs/qa.md` S-1). Target: one failing
read gives the answer of a commit with no fault; two give `CommitUnconfirmed`, and no store fault
of a commit's confirming reads leaves the commit as a plain `StoreUnavailable`. Not to be used to reach it: answering "stored"
without a read that says so, a pause between the readings, or a test that arms the fault before the
update.

## Demo

The owner runs the two scenarios over the HTTP API: a book is replaced while the store fails once,
and the answer is 200 with the new version; it is replaced while the store keeps failing, the
answer is 503, and a `GET` shows the new value.

## Key decisions

- **DEC-1** A store fault of the confirming read hides a stored write. The commit reads the
  confirmation twice at most, the second time at once, and raises `CommitUnconfirmed` when both
  readings fail. Because: only a read tells whether a guarded request wrote anything (S-2), a read
  can be repeated without harm, and a fault at one moment is gone at the second reading. So: the
  builder wraps the existing confirmation, and changes nothing inside it. Not: answer "stored" as
  soon as the update returned; a refused request returns the same way, so that would report refused
  writes as stored.
- **DEC-2** A caller must be able to tell "sent, outcome unknown" from "the store is down". The
  new error `CommitUnconfirmed` is a subclass of `StoreUnavailable`, exported from `rdf_persistence`,
  with no row of its own in the error table and no new problem type. Because: a library caller reads
  the class; a caller that catches `StoreUnavailable` keeps working, the batched commit included
  (S-10); and over HTTP a 503 during a write must be checked before a repeat in any case, since a
  fault of the update request leaves the same doubt (No-gos). So: the builder adds the class and
  its row to the test's table, and no surface code. Not: a problem type `unconfirmed`; it is a new
  value of the generated `ProblemSlug`, so a change of the model, the OpenAPI document and the
  TypeScript types, and it would cover one of the two doubtful cases only. The owner, 2026-12-29: "No, keep
  today's answer" (`inputs/qa.md`).
- **DEC-3** Other errors must not be hidden by the second reading. Only `StoreUnavailable` starts
  it; a conflict, a missing database or a defect of the toolkit is raised as today, after one
  reading. Because: `StoreUnavailable` is what the store port raises for a fault (S-4), and a
  conflict is an answer, not a fault. So: one `except StoreUnavailable`, nothing wider.
- **DEC-4** After-commit work must not run for a commit nobody confirmed. A commit that raises
  `CommitUnconfirmed` is not handed to `on_commit`; nothing is done to undo or mark it. Because:
  the rule is the one of a false conflict in `rp-messages` (S-7); a stored activity is pending in
  the store and the relay sends it to the event bus and the event streams on its next round (S-6),
  so only the observers in this process miss it. So: the builder adds no call and no clean-up.

## No-gos

- No key or header that makes a create safe to send again. A repeated create still makes a second
  aggregate; a repeated replace or move is still refused by its version, and a repeated delete
  finds the root gone (S-8).
- A fault of the update request itself keeps its answer of today, a plain `StoreUnavailable`: the
  store may still be applying the request, so no read settles it. The owner, 2026-12-29: "Leave it out"
  (`inputs/qa.md`).
- A write that is stored, confirmed, and then cannot be read back by the surface is not touched: it
  is `graphql-applied-answer` and `graphql-rest-coverage` D-2 (S-11).
- No pause, no count setting and no back-off between the two readings.
- No new problem type, no change of the model, the OpenAPI document or the TypeScript types.
- No change inside the diagnosis of a refused commit, and none to its two documented limits.

---

## What Changes

- `rp-aggregate-store`: a commit whose confirmation cannot be read is read again, then reported as
  unconfirmed, never as a plain store fault.
- `rdf_persistence.CommitUnconfirmed`: a new public error class, a `StoreUnavailable`. Additive; no
  **BREAKING** change.
- `docs/modules/ROOT/pages/howto/store-and-read.adoc`: what `CommitUnconfirmed` means and what to do
  (read, then decide). An existing page, so no row in `docs/pages-owed.toml`.
- `CHANGELOG.md`: one line under `[Unreleased]`, `Fixed`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-aggregate-store`: a new requirement, "A commit that cannot be confirmed is not reported as a
  store fault". It names itself the only case in which the one `ASK` of "Several aggregates of one
  tenant commit atomically" is asked twice; that requirement's text stays.

## Impact

`rdf_persistence/persistence/services/commit_request.py`, `rdf_persistence/core/domain/exceptions.py`
(not an input of the generated manifests, as the plan had said: D-14), `rdf_persistence/__init__.py`;
tests under `tests/unit/persistence/`, `tests/unit/api/`, `tests/unit/package/` and
`tests/feature/`; three pages, the generated reference partials and the changelog. The HTTP status
and problem type of every answer stay as they are.

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the confirmation is read twice | #1383 | as shaped | more page corrections than planned (D-9, D-13); one test that asserted the fault is removed (D-6); relaying by the relay's own interval has no test (D-7) |
| acceptance | #1385, #1387 | taken by the lead on the owner's standing words | the owner has not answered the report |
| docs | none | none owed (`evidence/docs-owed.md`) | none |

The success measure is met: both cases read as the target (`evidence/acceptance-report.md`,
section 6). Left open: what section 7 of that report names, except issue #1384, which #1386 closed
after the acceptance; issue #1324 stays open.
Each D-n from D-6 on is in `evidence/decisions-log.md`, the earlier ones in `design.md`.
