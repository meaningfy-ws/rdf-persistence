# Acceptance report: comment activities in a graph of their own (`comment-activity-graph`)

Written 2026-12-30 on `develop` at `c41fccb2e`. **Ten of eleven criteria pass. One, SPARQL on the
second store, Oxigraph, is only partly shown, so this report waits for your answer (section 8).**

## 1. In short

The library records every change as an *activity*: who did what, and when. These records are kept in
named sets of statements, called graphs, and the SPARQL endpoint for callers (*gated SPARQL*) offers whole
graphs. Activities on comments now have a graph of their own, which gated SPARQL offers to nobody. That
gives users one short rule: SPARQL finds who created or moved a book, and nothing about comments. The
event stream, the history and the messages between services give what they gave before. Records already
stored are moved when a service first starts on the new version, or when an older dump is restored.

## 2. What was done

After the plan ([#1376](https://github.com/meaningfy-ws/rdf-persistence/pull/1376)), three stages:

- **The name** ([#1390](https://github.com/meaningfy-ws/rdf-persistence/pull/1390)). Dumps, restores and
  tenant moves carry the new graph. A service refuses to start if the graph's name could meet another.
- **New records** ([#1392](https://github.com/meaningfy-ws/rdf-persistence/pull/1392)). A change that
  touches a comment and something else is recorded across the two graphs, and read back as one.
- **Stored records** ([#1394](https://github.com/meaningfy-ws/rdf-persistence/pull/1394)). The migration to
  layout version 4, two ways back to the earlier version, and the upgrade notes.

## 3. How it was done

One function decides which graph holds each statement, and the migration follows the same rule. The reads
were changed before the writes, so records in either layout could be read at every step. Files recorded
before the reads and writes changed prove that the readers give the same as before. Each stage had an
independent review, an attempt to break it and a separate check. These found six critical faults, all
fixed before the merges.

## 4. Decisions to vet

Full text in the [decisions log](decisions-log.md). The recommendation is to keep each one.

- **Restoring an old dump can be slow (D-50, D-55).** It is migrated in memory: about 14 seconds for 1,200
  records of comments, and 19 for one change that holds 200 comments. The upgrade notes advise to upgrade
  a large tenant in the store instead.
- **A restore trusts the version written in a dump (D-51).** A dump altered by hand to claim version 4 is
  not checked against that layout.
- **Three Python functions take a new optional argument, `registry` (D-54),** and `Tenancy.registry_of`
  gives its value. Existing calls work. An application that runs migrations itself should pass it.
- **Some unusual settings are refused at start (D-21, D-22, D-24, D-25),** where the new graph's name could
  meet an application's own data. Two rare ones, with random ids of 8 characters, are refused although
  nothing meets. The upgrade notes name them.
- **An application's own nested values (D-49, D-55).** Values that several records share, or that are
  nested more than one level deep, may stay or move with one of the records. No command of the library
  makes such values.
- **Form and process (the other entries from D-11 on).** No consequence for users.

Your answer of 30 December on the architecture overview (D-60) is not carried out here: a development change
may not edit the architecture source, so the two lines need a change of their own (D-63).

## 5. Demo and assessment

An agent ran the demo on 2026-12-30 with the example library application over HTTP, on real stores. You did
not watch it. It posted, answered and removed comments, moved a book with a comment, and asked for the
activities. It then restored a dump made with the version before the upgrade. The
[demo record](acceptance-demo.md) has every step and what was not shown.

| # | Criterion | Evidence | Reading |
|---|---|---|---|
| 1 | For every kind of caller, no SPARQL answer holds a comment or an activity on one | Unit tests for each kind of access; the demo on Fuseki, 178 queries. For an agent as caller, only its admission is tested | **pass** |
| 2 | The same on both stores, Fuseki and Oxigraph | Fuseki: shown. Oxigraph: see below | **partly shown** |
| 3 | The same for a tenant stored in the earlier layout | Fuseki: demo. The migration steps: container tests on both stores. SPARQL on Oxigraph: as 2 | **pass**, with the limit of 2 |
| 4 | Stream, subscription, history and messages are unchanged | Files recorded before the reads and writes changed, not altered since; the demo compares stream and history with the earlier version itself | **pass** |
| 5 | The existing tests of events, history and comments keep their expectations | The tests pass; their changes were read | **pass** |
| 6 | Not allowed: rewriting the client's query or changing the stream to get there | The changes were read | **pass** |
| 7 | The six invariants of the design hold | Each has its tests, and they pass | **pass** |
| 8 | Reading two graphs takes at most three times as long | Section 6 | **pass** |
| 9 | Both ways back work | Restore of the old dump: demo on both stores. The two updates: container test on both stores, comparing the stored data; no earlier version was started on it | **pass** |
| 10 | The limits of the plan hold: no new setting, no change to comments, no way to read these activities by SPARQL | Each read against the three stages | **pass** |
| 11 | Every scenario has a test, and the specification is valid | `make check-map`, `openspec validate --strict` | **pass** |

**Criterion 2 on Oxigraph.** What was shown:

- A caller from whom one book is hidden gets answers, and none holds a comment. By the documented rule such
  a caller is offered no activities at all.
- A caller from whom nothing is hidden gets no row, not even for books. The cause is the known fault of
  `pyoxigraph` with an empty filter, for which you put the Oxigraph work on hold on 23 December
  ([#1211](https://github.com/meaningfy-ws/rdf-persistence/pull/1211)). It is older than this change.
- In the store itself, a query over a set of graphs without the comment graph gives nothing from it.

So this part of criterion 2 is not shown on Oxigraph. Recommendation: accept, and repeat this one demo step when the Oxigraph work goes on.

**The gate.** `make check-all` passed for the last stage at `7ad0c26ac`, and the container tests at
`acb4715`; no library code changed after that. The full gate runs once more before this report is merged.

## 6. Measurements

| Measure | Target | Measured |
|---|---|---|
| Reading 500 divided records against whole ones, Fuseki | at most 3 times | history 0.75, waiting events 1.07 |
| The same, Oxigraph | at most 3 times | history 1.07, waiting events 0.69 |

Measured in stage 2 on a busy machine (load about 25). How long the migration of a large tenant takes in the
store was not measured; the upgrade notes say to try it on a copy.

## 7. Left open

- The demo step on Oxigraph, as above.
- [#1389](https://github.com/meaningfy-ws/rdf-persistence/issues/1389) holds the minor findings of the
  reviews.
- The architecture overview does not name the two new modules yet. A change of its own adds them, checks the
  whole page and moves its "checked" date (D-63).
- Nothing is released. A release needs your separate yes.

## 8. Your answer

Your standing acceptance does not cover this report, because criterion 2 is not fully shown. Please answer
`accept comment-activity-graph` or `reject comment-activity-graph: <what is wrong>`.
