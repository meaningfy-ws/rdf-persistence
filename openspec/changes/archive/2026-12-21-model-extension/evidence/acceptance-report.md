# Acceptance report: model-extension

Written 2026-12-21 by the close lead. Appetite MEDIUM, so the demo is offered, not mandatory; it
was run anyway.

## 1. In short

A model built on the toolkit can now add its own field to a toolkit class it does not write, for
example a `severity` on a comment, and the toolkit stores, reads and serves it. Three smaller
gaps closed beside it: a comment can point at a passage of the page it discusses, the file
metadata states which W3C terms it stands for, and an aggregate's change history can be read
(as a list, in the W3C's provenance vocabulary). Text written as a short prefixed name such as
`ex:a` is now expanded to the full web address before it is stored, instead of being kept as
a literal.

## 2. What was done

| Stage | What changed for a user | PR |
|---|---|---|
| 1. W3C forms | Comments take an anchor (a quoted or positioned passage); file metadata maps to LDP, DCAT, SPDX and PROV terms in the model reference; prefixed names are expanded on write (a behaviour change, in the CHANGELOG); a comment can be committed in the same transaction as the aggregate it comments on (#762) | [#972](https://github.com/meaningfy-ws/rdf-persistence/pull/972) |
| 2. The history | `GET {member}/history` and `Collaboration.history` list the activities that created or replaced an aggregate, oldest first, under the aggregate's read rule; the route cannot be switched off | [#1132](https://github.com/meaningfy-ws/rdf-persistence/pull/1132) |
| 3. A declared extension | A class marked extensible (`Comment`) can be extended by one consumer class that keeps its identity and adds optional fields; the generator checks the declaration; the comment route takes `fields`; the converter reports a drawn link it does not generate; a how-to page explains it | [#1155](https://github.com/meaningfy-ws/rdf-persistence/pull/1155) |

## 3. How it was done

Each stage was one pull request with its own tests, review and docs. The extension is declared in
the model (a class tagged as extending `Comment`), checked by the generator, and then read as data
by generic code, so the toolkit holds no consumer term. The toy library carries the example,
`ReviewComment`.

## 4. Decisions to vet

None of these was validated by the owner; all can be undone.

- D-15 to D-17 (stage 1, lead's choices during the build and after the rebase): module size
  ceilings raised with reasons; one `Transaction` read made public, two private checks called
  from the collaboration package. Recommendation: accept; the cleanup is the open issues below.
- D-21 (stage 2): the history's body is a new `aggregate_activities.py` because the file the plan
  named had moved. Recommendation: accept.
- Stage 3 (hand-over note): the `most_specific` rule (52 dependents, CRITICAL impact) was built
  without asking, because it cannot change a schema that declares no extension. An `sh:node`
  redirect was added beyond the plan and has no test (issue #1156). Recommendation: accept; add the
  test with #1156.

## 5. Demo and assessment

Run on 2026-12-21 on the head of `develop`, through the toy service in-process (a real router, a
real store, a user with a `reviewer` role). The script is `evidence/demo.py`, its output
`evidence/demo-output.txt`. Seen:

| Request to `POST {book}/comments` | Answer |
|---|---|
| `{"body_value": "Cite this", "fields": {"severity": "major"}}` | `201`, the comment carries `"severity": "major"` |
| `{"body_value": "Plain"}` | `201`, no `severity` key |
| `{"body_value": "hi", "fields": {"body_value": "y"}}` | `422`, "fields.body_value: not a slot that ReviewComment adds"; nothing stored |
| `{"body_value": "hi", "fields": "major"}` | `422`, "fields must be an object" |
| `GET {book}/comments` | the thread lists `major` on the first comment and nothing on the second |
| `GET /openapi.json` | `CommentRequest.fields` refers to the `ReviewComment` component |

Verdict against the EPIC's criteria (a consumer adds a field to a toolkit class and it round-trips;
the four W3C forms exist): pass. `make check-map CHANGE=model-extension`: every scenario of the
change has a test. The anchor, the history, the file mappings and the compact-IRI expansion are
proved by their scenario tests (stages 1 and 2 gates); the demo shows the extension only, as asked.

## 6. Measurements

No measure defined: the plan sets no numeric target.

## 7. Left open

Follow-ups, none a blocker, all in `tasks.md` "Open issues" and issue #1156:
a length cap on selector texts; public names for two `Transaction` checks; splitting
`discussion.py`; checking `howto/store-and-read.adoc` whole; the upgrade note for the
compact-IRI change at the next release; re-reading the `split-the-themes` paths; the nine
under-the-floor lines of #1156. Not built, by design: other selectors, an extension drawn in EA,
further extensible classes, `prov:wasRevisionOf`, a JSON-LD history.

## 8. Your answer

Reply `accept model-extension` or `reject model-extension: <what is wrong>`.
