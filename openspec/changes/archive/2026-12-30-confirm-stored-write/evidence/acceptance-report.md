# Acceptance report: a stored write is not answered as failed (`confirm-stored-write`)

Written 2026-12-30 on `develop` at `e4e78dbf5`. **All eight criteria pass.**

## 1. In short

When a service saves a change, the library sends it to the database (the store) and then reads back
whether it was saved. If the store failed at the moment of that read, the caller was told that the write
had failed, although it was saved. A client that then sent a create again had two objects. Now the library
reads a second time. If the store answers, the caller gets the normal answer. If it fails again, the caller
gets a new error, `CommitUnconfirmed`, which says that the change may be stored. Clients of the HTTP API,
GraphQL and MCP (the interface for AI tools) keep the answer they got before in that case: 503,
"unavailable".

## 2. What was done

One stage, [#1383](https://github.com/meaningfy-ws/rdf-persistence/pull/1383), after the plan
([#1337](https://github.com/meaningfy-ws/rdf-persistence/pull/1337)):

- the second read, in the one place through which every write passes;
- the new error class, which Python code can import from `rdf_persistence`;
- two scenarios over the HTTP API and ten test cases below it;
- a paragraph in the how-to page on storing and reading, two clauses in the architecture pages, and a
  changelog entry;
- the correction of about 14 older false statements found on those three pages.

## 3. How it was done

The second read follows the first at once, with no pause and no setting. Only a store fault starts it; a
conflict or any other error is raised as before. The new error is a kind of the existing
`StoreUnavailable`, so code that catches that one keeps working. An independent reviewer read the whole
change and found one critical fault, a false sentence on a page. It was corrected before the merge.

## 4. Decisions to vet

Full text in the [decisions log](decisions-log.md).

- **A rare false conflict can happen for a little longer (RISK-6 of the [design](../design.md)).** If a
  second writer changes the same object while the first read is failing, the first writer is told
  "conflict", although its write was stored and then replaced. Before, it was told that the store had
  failed. Recommendation: keep.
- **One path has no test (D-7).** After an unconfirmed write, the event about it is sent on the next
  regular round of the relay, the part that sends out events (every 5 seconds by default). The test starts
  that round itself instead of waiting for it. Recommendation: keep.
- **The three pages were corrected beyond the plan (D-9, D-13).** Renewing their "checked against the
  code" date required every statement to be true. Recommendation: keep.
- **One old test was removed (D-6).** It asserted the fault that this change corrects; new cases replace
  it. Recommendation: keep.
- **Small matters of form (D-8, D-10 to D-12, D-14).** No consequence for users. D-14 also records that
  the plan was wrong on one technical point, which changed nothing in the result. Recommendation: keep.

## 5. Demo and assessment

The demo is the two scenarios of the [feature file](../features/confirm-stored-write.feature). They were
run on `e4e78dbf5` as automated tests: HTTP requests to a small example service, over an in-memory store
that is told to fail. They were not run against a real database, and the owner did not watch them. The two
scenarios and the ten cases passed.

| # | Criterion | Evidence | Reading |
|---|---|---|---|
| 1 | Demo: the store fails once after the write; the replacement is answered 200 with a new version | First scenario. A read then shows the new label at the version that was answered | **pass** |
| 2 | Demo: the store keeps failing; the answer is 503, and a read shows the new value | Second scenario. The new label is stored at a new version, and the event about it is sent | **pass** |
| 3 | One failed read gives the answer of a write with no fault | Cases for add, replace and remove; two more for a write refused because another writer came first, which is still a conflict | **pass** |
| 4 | Two failed reads give `CommitUnconfirmed`, never a plain `StoreUnavailable` | Cases for add, replace, remove and a write in batches. Every write passes through the one place that was changed | **pass** |
| 5 | Work after a save is started at most once, and never for a write that raised an error | The same cases count the calls: one after one failed read, none after two or after a conflict | **pass** |
| 6 | Not allowed: answering "stored" without a read that says so, or a pause between the reads | The code of #1383: success is returned only from a read, and there is no pause | **pass** |
| 7 | Not allowed: a test that makes the store fail before the write | Both test files start the failure only when the write has been answered | **pass** |
| 8 | The limits hold: no new problem type, no change of the model, the OpenAPI document or the TypeScript types, no release | None of these is among the 32 files changed by the plan and the stage together. Nothing was released | **pass** |

**The gate.** `make check-all` passed on `20a335a63`; after it only the hand-over note and the generated
roadmap page changed. A first run was red on three repository rules of form, which were then met. The
container tests were not run, because no database adapter changed.

## 6. Measurements

The answer to a write that the store accepted, when the reads after it fail:

| Case | Before | Target | Now |
|---|---|---|---|
| One read fails | a store error | the answer of a write with no fault | as the target |
| Two reads fail | a store error | `CommitUnconfirmed` | as the target |

The fault with one failed read was reproduced at planning on 2026-12-28, and again on 2026-12-30 before
the build. The "before" of two failed reads follows from it: the first failed read already gave the error.

## 7. Left open

- A client of the HTTP API cannot tell "may be stored" from "the store is down": both are 503. This is
  your decision of 2026-12-29 ("No, keep today's answer").
- When the store fails on the write itself, not on the read after it, the answer is unchanged. You left
  this out on 2026-12-29.
- In a long outage the caller can wait for two read timeouts instead of one (30 seconds each by default).
- [#1384](https://github.com/meaningfy-ws/rdf-persistence/issues/1384) holds two small documentation
  points.
- [#1324](https://github.com/meaningfy-ws/rdf-persistence/issues/1324) stays open. Among other things it
  names a comment that is stored although the read of its thread fails, which this change does not touch.

## 8. Your answer

Your standing acceptance of 2026-12-20 is applied in the next step when every criterion passes, and every
one does. To overrule it, reply `reject confirm-stored-write: <what is wrong>`.
