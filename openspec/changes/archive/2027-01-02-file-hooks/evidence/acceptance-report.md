# Acceptance report: a file's hooks fill fields and learn what a change left behind (`file-hooks`)

Written 2027-01-02 on `develop` at `3749eab73`. **All twelve criteria pass.**

## 1. In short

An application that serves files can run its own code when a file is stored. Until now that code could not
set fields of the file from its content in the same write, and it was never told what the file was before a
change, or that a file was removed. Now the application can register a *fill hook*, code that works out
named fields from the file's bytes; they are stored together with the file, and a client cannot set them.
The application's callback after a change also receives the file as it was before, and a new kind of
callback runs after a removal. An application that uses none of this gets the calls it got before.

## 2. What was done

Two stages, merged in one pull request, [#1420](https://github.com/meaningfy-ws/rdf-persistence/pull/1420),
after the plan ([#1372](https://github.com/meaningfy-ws/rdf-persistence/pull/1372)):

- Stage 1 ([issue #1279](https://github.com/meaningfy-ws/rdf-persistence/issues/1279)): a callback receives
  the earlier file, and an application can register callbacks for a removal.
- Stage 2 ([issue #1278](https://github.com/meaningfy-ws/rdf-persistence/issues/1278)): the fill hook. The
  model names the filled fields with the existing annotation `rp_derived`. A document that names one is
  refused with 422, and GraphQL's update does not offer them.
- Five documentation pages and the changelog, upgrade notes included.

## 3. How it was done

The existing upload, callbacks and annotation were extended; no new mechanism was added. The fill hook
runs before the file is stored, so a hook that fails stops the upload and nothing is stored. The earlier
file is the one the write has already read, so no extra read is made. Independent reviewers read both
stages and found nothing critical; a separate checker passed both.

## 4. Decisions to vet

You decided the main points yourself on 2026-12-29. These were taken in delivery; the full text is in the
[decisions log](decisions-log.md).

- **The earlier file holds every field, also those the caller may not read (D-19), and the how-to page does
  not say so.** An application that passes it on could show someone a field they may not see.
  Recommendation: keep the behaviour, and add one sentence to the page with the next change to it.
- **Small review points were left unrepaired (D-16, D-19, D-25, D-26).** One is visible in operation: when a
  removal callback fails, the log says "after_commit callback failed". Two
  are on how-to pages: samples name a field `edition` that their class does not have, and the page linked
  for removals does not cover removals. The rest are wording in pages and code descriptions, one doubtful
  line in a how-to sample, and two missing test cases or markers.
  Recommendation: keep.
- **Both stages went in one pull request, and the close is one step (D-20, D-21)**, after your words "do the
  minimum necessary". Recommendation: keep.
- **No separate attack tester was used (D-14, D-22).** The review of stage 2 tried 18 documents on three
  write routes and found no way to set a filled field. Recommendation: keep.
- **Stage 2 is about twice the planned size (D-26):** 232 added source lines against about 115.
  No consequence for users. Recommendation: keep.

## 5. Demo and assessment

An agent that had neither built nor reviewed the change ran the demo on `3749eab73`. It used the example
service of the tests over its HTTP API, inside one process, on an in-memory store. No real database was
used, and the owner did not watch it. The requests and answers are in the
[transcript](demo-transcript.md).

| # | Criterion | Seen | Reading |
|---|---|---|---|
| 1 | Demo: upload an ontology file; its count of classes is in the answer, at the version a read then shows | "3 classes"; same version and same document | **pass** |
| 2 | Demo: a document that sets the count is refused | 422, on the upload and on the document change | **pass** |
| 3 | Demo: move the file to another edition; the log names the edition it left | The log line names edition A | **pass** |
| 4 | Demo: delete the file; the log names the file that was removed | The log line names the file | **pass** |
| 5 | Target: an upload writes the file in one commit, and the answered version is the stored one | One commit writes the file, with its filled fields | **pass** |
| 6 | Target: a document naming a filled field is refused | 422 on all three write routes, for both fields | **pass** |
| 7 | Target: a document change keeps the filled fields | Kept over the HTTP API and GraphQL | **pass** |
| 8 | Target: after a move from A to B the callback can name A | Yes | **pass** |
| 9 | Target: a removal reaches its callback | One call each over the HTTP API and GraphQL | **pass** |
| 10 | Not allowed: a second commit inside the service | One write in the code; as many store updates with a hook as without | **pass** |
| 11 | Not allowed: a read after the commit to find the earlier file | It is read before the write; a removal makes the same store calls with a callback as without | **pass** |
| 12 | Not allowed: a change for an application that registers nothing new | The same script gives the same output before and after the merge | **pass** |

Criterion 12 has the one exception you accepted on 2026-12-29: a file class that already inherits
`rp_derived` from an ancestor it shares with a client-written class does not start until it has a hook.

All 26 scenarios of the [feature file](../features/file-hooks.feature) have a passing test (378 tests in
eight files).

**The gate.** `make check-all`, the repository's full check, passed on `7402211`, before the merge of #1420.
A first run was red on two generator tests: a stored example to renew, and a scenario row that stated the
rule this change replaces. Both were put right without a code change (D-28).
The container tests were not run, because no database adapter changed beyond generated records.

## 6. Measurements

| Measure | Before | Target | Now |
|---|---|---|---|
| Commits to store a file with its filled fields | two, and the answered version is stale | one, and the answered version is the stored one | as the target |
| A client's document that names a filled field | may set or clear it | 422; a document change keeps it | as the target |
| What a callback knows of the earlier file | nothing | the edition it left | as the target |
| A removal | calls nothing | reaches its callback | as the target |

"Before" is the baseline the plan recorded for `86202132d`; it was not measured again. The store receives other small updates during an upload,
for the loaded graph and the event; none of them writes the file, and they are there without a hook too.

## 7. Left open

- No automated test counts the commits of an upload; the count is from this demo.
- Nothing was run against a real database.
- Files stored before a class names its filled fields keep their old values until their bytes are replaced.
- The typed client gives no warning when a filled field is sent; you accepted this, and the page says it.
- A callback is lost if the process stops between the commit and the call. A write or removal answered 503
  because its commit was not confirmed calls no callback, though the change may be stored. If the earlier
  file cannot be decoded, the callback runs without it and a warning is logged.
- The change is not in release 0.45.0. A release needs your word.

## 8. Your answer

Reply `accept file-hooks` or `reject file-hooks: <what is wrong>`. Your standing acceptance of 2026-12-20 is
not applied: it holds once the report is merged, and here the report and the archive are in one pull request
([acceptance](acceptance.md)).
