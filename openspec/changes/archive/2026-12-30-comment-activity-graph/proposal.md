# EPIC: Comment activities in a graph of their own

**Parents:** `rp-sparql-surface` · `rp-messages` · `rp-schema-migrations` · `rp-iri-policy` · `rp-tenancy` · the owner's decision of 2026-12-29 (`inputs/seeds/seed.md`)
**Starts after:** none
**Extends:** the activity record of a commit (`rdf_persistence/persistence/services/commit_request.py`, `outbox.py`) and the toolkit's migration chain (`rdf_persistence/model/migrations/`)

## Why

Gated SPARQL offers no comment: its dataset is the aggregates of served classes, and a comment is
a record the toolkit writes itself. The rule for a user is as short for the *activities* on
comments (who posted, replied or removed, and when):
**comment activities are kept in a graph of their own, which gated SPARQL does not offer.**

The rule takes this form because a SPARQL dataset is chosen by whole graphs: one rule and one
graph per kind of record. A rule about one kind of record holds, and can be checked, when that
kind has its own graph: it then rests on the dataset the service names. Activity records are kept
per tenant in the *provenance graph*; this change gives the comment activities a second graph. The
owner decided on
2026-12-29 to plan the layout change as a change of its own, for new records and for stored ones.

A *comment activity* is the part of a commit's activity record that says a comment was created,
changed or removed, together with every statement of that record that names the comment. The
*comment activity graph* is the second graph, one per tenant, that holds them.

## Appetite

LARGE: the stored layout of one kind of record changes; the commit, the relay, the replay, the
history, the tenant's graph set and the migration chain each follow it; stored data migrates.

## Kind

development

## Solution outline

- Each tenant has a comment activity graph beside its provenance graph, named from it (DEC-3).
- A commit writes its record across the two graphs in one transaction: the comment's part and the
  statements naming the comment go to the comment activity graph, the rest stays; a record that
  only changes comments goes there whole (DEC-2).
- The relay, the event stream, the subscription, the history and the message bus read the two
  graphs as one record and give what they give before the change (DEC-5).
- Gated SPARQL never has the comment activity graph in a dataset, for any caller (DEC-1).
- A toolkit migration moves stored comment activities; a dump of an earlier version is migrated on
  restore (DEC-4, DEC-6).
- The dump, the restore and the tenant move carry the graph; the IRI policy refuses a setting under
  which its name meets another graph (DEC-3).

## Success measure

Measured by tests, from two inputs:

1. *The rule.* For a tenant with a comment posted, replied to and removed, a workflow move stored
   with a comment, and a comment that joined another commit, for each kind of caller that gated
   SPARQL admits: no answer of gated SPARQL holds a comment's IRI or a statement of the comment
   activity graph, on every supported store (Fuseki and Oxigraph) and after the migration of a
   tenant stored in the earlier layout.
2. *Nothing else moves.* The activities decoded from the event stream, the subscription, the
   history and the message bus for the same tenant equal those decoded on `develop` at
   `589e1bde6`, the baseline, kept as golden files; the existing suites of events, history and
   comments pass with no changed expectation on what an event, a history or a comment read gives.
   A test that looks into the stored graphs directly reads both graphs, and asserts the same.

Not to be used to reach it: a check or a rewrite of the client's query, a change to what the event
stream gives, a changed expectation on what an event, a history or a comment read gives.

## Demo

The owner posts a comment on a book of the toy library and moves a book with a comment, then sees
in the event stream the same activities as before, and with gated SPARQL the activities on books
and none on comments; then restores a dump taken before the upgrade and sees the same.

## Key decisions

- **DEC-1** The rule on comment activities in gated SPARQL needs one form a user can be told and a
  test can check. Comment activities are kept in a graph of their own, and gated SPARQL offers that
  graph to no caller. Because: a dataset is chosen by whole graphs, so one kind of record with one
  graph gives one rule, which rests on the dataset. So: the builder adds the graph to no dataset
  and writes the tests that pin it for every kind of caller.
- **DEC-2** One commit can change a comment and another aggregate, so its record does not belong to
  one graph as a whole. The record is split: each part about a comment, each statement that
  names that comment, each statement in the toolkit's own comment vocabulary and what a comment
  command says about itself, its kind and the object it was about (design D-2; added by the owner
  on 2026-12-30, D-35), goes to the comment activity graph; everything else stays in the provenance
  graph; a record all of whose parts are about comments goes whole. What stays holds no reference
  to the comment, no count of parts and no version token of the comment. Because: the record of
  everything that is not a comment stays whole and usable for audit; moving a mixed record whole
  would take a workflow move out of the audit. So: the builder writes the placement as one pure
  function with a property test, and the commit uses it. **This fixes the stored layout.**
- **DEC-3** The comment activity graph needs a name in every tenant. Its IRI is the provenance
  graph's IRI followed by `/comments`, a constant of the layout; the IRI policy gains no field.
  Because: one more template is one more setting to keep consistent, and a stored tenant has no
  value for it; a derived name follows the provenance graph wherever a policy puts it, and a
  migration can compute it. So: the builder adds the constant and the function, makes the policy
  check refuse a setting under which the name meets another graph of the tenant, and treats the
  graph on purpose in every place that lists, dumps, moves, deletes or offers graphs (design D-1).
- **DEC-4** A migration step writes only into the graph it matched, so no step can move a stored
  statement to a sibling graph. A step gains one optional field that names a sibling graph, by
  suffix, to insert into. Because: the stored records must follow the layout through the same
  chain, guard and stamp as every other migration, on a live store and on a dump. So: the builder
  adds the field to the step model; a file without it gives the same request, byte for byte.
- **DEC-5** Splitting a record must not change what a consumer of events receives. Commit, relay
  and replay write and read both graphs in one transaction, and the event stream, the subscription,
  the history and the message bus give exactly what they give before the change. Because: the
  change is to where a record is kept, not to what it says. So: the builder proves it by golden
  files taken on the baseline, for a comment-only record, a mixed record and a record with no
  comment.
- **DEC-6** Stored records and dumps exist in the earlier layout. The toolkit's schema version goes
  from 3 to 4 with a migration that moves stored comment activities; a dump of version 3 is
  migrated on restore; the way back is a restore of the dump taken before the upgrade, or a stated
  reverse update (design D-8). Because: the rule must hold for every stored record, not only for
  new ones. So: the builder writes `3__4.yaml`, its tests on both layouts, and the upgrade note.
- **DEC-7** At LARGE the spec deltas are written by one subagent. Kept.

## No-gos

- No change to comments or to what the event stream gives.
- No change to the SPARQL subset, to the refusal of `FROM` and `FROM NAMED`, or to which caller
  gated SPARQL admits.
- No way to read comment activities through SPARQL, for any role.
- No new field in the IRI policy and no setting for the graph's name.
- No general way for a migration step to write to any graph: one sibling, by a checked suffix.
- No change to the activity record's vocabulary or to the decoded activity.
- No record for comments removed together with their aggregate: such a removal writes no part
  about the comment, before and after.

---

## What Changes

- `rdf_persistence/iris/`: the comment activity graph's name and the policy check.
- `rdf_persistence/persistence/services/`: the commit writes a record across two graphs; the
  outbox reads and marks across two graphs. **BREAKING** for stored data: layout version 4.
- `rdf_persistence/tenancy/services/`: the tenant move and the restore accept the graph.
  **BREAKING** for the dump: a dump made after the upgrade holds one more graph and the stamp 4,
  which an earlier service refuses.
- `rdf_persistence/migrations/` and `model/technical/migrations/`: the optional field of a step;
  `model/migrations/3__4.yaml`.
- The rule for a reader of gated SPARQL: a query finds no comment activity, and of a commit that
  also changed a comment it finds the record without the comment's part.
- **BREAKING** for a custom IRI policy under which the derived name meets another graph, or whose
  provenance graph ends with `/comments`: the service refuses to start and names what meets.
- **BREAKING** for the migration file format only by addition: one optional field of a step.
- `migration_request`, `migrate_database` and `migrate_dataset` take an optional `registry`, whose
  value `Tenancy.registry_of` gives.
- Docs: `howto/gated-sparql.adoc`, `howto/iri-policy.adoc`, `howto/event-driven.adoc`,
  `howto/migrate.adoc`, `reference/upgrade-notes.adoc`, `reference/migration-files.adoc`,
  `architecture/data-flows.adoc`; the changelog; `tests/feature/surface_parity.feature`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-sparql-surface`: gated SPARQL offers no comment activity.
- `rp-messages`: where the record of a commit is kept.
- `rp-schema-migrations`: a step may insert into a sibling graph; the toolkit's migration to 4.
- `rp-iri-policy`: the comment activity graph's name and its check.
- `rp-tenancy`: the dump, the restore and the move carry the graph.

## Impact

- An operator: upgrade and way back in `reference/upgrade-notes.adoc` (design D-8). The migration
  rotates every version token of the tenant, as every migration does.
- A consumer of events, of the history or of the message bus: nothing changes.
- A reader of gated SPARQL: the rule above.
- Open changes: none starts after this one, and this one waits for none.

## As delivered

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the name | #1390 | as shaped | two rare policies with random ids of 8 characters are refused at start though nothing meets (D-24, D-25) |
| 2 new records | #1392 | as shaped, with DEC-2 as the owner widened it (D-35) | what a comment command says about itself, its kind and the object it was about, is kept in the comment activity graph too |
| 3 stored records | #1394 | as shaped | eleven migration steps where the plan had nine (D-39); three Python functions take the optional `registry` (D-54) |
| acceptance | #1395 | accepted by the owner | one of eleven criteria is partly shown (D-61, D-62) |
| docs | #1398 | the changelog, the upgrade notes and two more pages | the independent read added the two pages (D-64) |

The success measure is met on Fuseki. On Oxigraph, gated SPARQL gives a caller with nothing hidden
no row, by a known fault of `pyoxigraph`; that step is repeated when `second-store` goes on (#1211).
Left open: the minor findings in #1389, and the two module names in the architecture overview, which
need a change of kind architecture (D-63). Each D-n from D-11 on is in `evidence/decisions-log.md`,
the earlier ones in `design.md`.
