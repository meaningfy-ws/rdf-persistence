<!-- SECONDARY INPUT: preserved, never groomed. The EPIC (proposal.md) is the primary truth. -->

# Question round of comment-activity-graph

## Intake

Read: `seeds/seed.md`; `rp-sparql-surface`, `rp-messages`, `rp-schema-migrations`, `rp-iri-policy`,
`rp-tenancy`, `rp-events`; the code on `develop` at `589e1bde6`: the commit request
(`persistence/services/commit_request.py`, `write_request.py`), the outbox (`outbox.py`), the
activity record (`provenance/services/provenance.py`), the dataset of gated SPARQL
(`api/services/gated_sparql.py`), the tenant's graphs (`iris/`, `tenancy/services/tenant_move.py`,
`tenant_restore.py`, `tenant_dump.py`), the migration steps
(`migrations/services/step_operations.py`, `model/migrations/`), comments
(`discussion/services/`), transitions (`workflow/services/transitions.py`);
`howto/gated-sparql.adoc`; `tests/feature/surface_parity.feature`.

Three facts of the code shaped the questions:

- one commit can change a comment and something else: a workflow move stored with its comment, and
  a comment that joins a caller's transaction;
- a migration step writes only into the graph it matched;
- a comment class an application extends is stored under the toolkit's comment class, and so is
  named by that class in its activity record.

## Round 1, sent and answered 2026-12-29

| # | Question | Recommendation | Answer |
|---|---|---|---|
| Q1 | One commit can change a comment and another aggregate. Does its record go whole to the second graph (B), or is it split, the comment's part going there and the rest staying (A)? | A, split | A: the record of everything that is not a comment stays whole and usable (DEC-2) |
| Q2 | Is the second graph's IRI derived from the provenance graph's IRI by a fixed suffix, with no new field of the IRI policy? | Yes | Yes, on two conditions: the design shows that it cannot be the name of a graph an application or another tenant names, and every place that lists, dumps, moves, deletes or offers graphs treats it on purpose, the SPARQL dataset first (DEC-3) |
| Q3 | May a migration step gain one optional field that names a sibling graph to insert into? | Yes | Yes: optional, and existing migration files keep working unchanged (DEC-4) |

Conditions the answer added, each taken into the design:

1. What stays in the provenance graph after a split holds no reference to the comment, no count of
   parts and no version token of the comment (design D-2, INV-2).
2. Commit, relay and replay write and read both parts in one transaction: the event stream, the
   subscription, the history and the message bus give exactly what they give before the change,
   and a test proves it (design D-4, D-5, INV-3).
3. The migration can run again after a stop halfway and has a stated way back (design D-7, D-8).
4. The migration recognises a stored comment of an application class that extends the comment
   class, and a removed comment whose class is only in its record (design D-2, D-7).

## Facts that must stay true, and what the change must prove

Taken from the answer, with no further question: INV-1 to INV-5 of `design.md` and the scenarios of
the spec deltas. INV-6 restates condition 3 and 4 for the migrated state and is the planner's
wording: the owner confirms it with the pull request. Risks: RISK-1 to RISK-8 of `design.md`;
RISK-1, RISK-7 and RISK-8 are the owner's to accept, in the pull request.
