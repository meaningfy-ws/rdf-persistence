> Derives from: EPIC `comment-activity-graph` (`proposal.md`)

## Records touched

- Specs: `rp-sparql-surface`, `rp-messages`, `rp-schema-migrations`, `rp-iri-policy`, `rp-tenancy`
  (deltas in `specs/`); `rp-events` is read and not changed.
- Model: the toolkit's metamodel `rdf_persistence/model/rp.yaml`, version 3 → 4; the step model
  `rdf_persistence/model/technical/migrations/rp_migrations_services.yaml` (`MigrationStep`).
- Contracts: the migration file format (`reference/migration-files.adoc`); the dump
  (`FORMAT_VERSION` stays 1: the archive's form does not change, only the graphs in it).
- Decisions of earlier changes that stay as they are: PD-3 (the statements of a record), PD-6 and
  PD-8a (parts skolemised under the provenance graph), PD-10 to PD-12 (the relay), PD-14 (a
  restore publishes nothing again), PD-21 and PD-26 (the step request).

## Context

Terms used below, each defined once:

- *record*: the statements one commit writes about itself: the activity's own statements (types,
  times, who, the served command's slots), its *parts* (one node per generation or invalidation,
  with `rp:entity`, `rp:entity_version` and, when known, `rp:entity_class`), each *link* from the
  activity to a part (`rp:generations`, `rp:invalidations`), and, with a service agent, the
  delegation statements.
- *provenance graph*: the tenant's graph of activity records (`Iris.provenance`).
- *comment activity graph*: the tenant's second graph, added by this change (D-1).
- *comment part*: a part whose `rp:entity_class` is `oa:Annotation` (`v.ANNOTATION`).
- *comment-only record*: a record with at least one part, all of them comment parts.
- *mixed record*: a record with a comment part and another part.
- *home graph* of a record: the graph that holds the statement `a rp:Activity` and the relay mark.

How the code stands on `develop` at `d3df8c7c2`, where the facts first read at `589e1bde6` were
checked again on 2026-12-30 (`evidence/decisions-log.md`):

- `CommitRequest._record` (`persistence/services/commit_request.py`) skolemises the record under
  the provenance graph and fills `RECORD` (`write_request.py`), one marked `INSERT` in the commit's
  single update request. `ID_FREE`, `RECORDED` and `ID_TAKEN` look in the provenance graph.
- `CommitRequest._settled` reads the confirmation (`_confirmed`) once more after a store fault and
  raises `CommitUnconfirmed` after a second one. The confirmation asks `RECORDED` and, for an
  overtaken commit, `ID_TAKEN`: the same two templates, through the same call sites.
- `Outbox` (`persistence/services/outbox.py`) reads records with `READ_ACTIVITIES`,
  `READ_HISTORY`, `READ_PENDING`, `READ_RELAYED_AT`, `READ_RELAYED` and marks them with
  `MARK_ACTIVITY`; every pattern is inside `GRAPH $provenance`.
- Every toolkit comment is stored typed `oa:Annotation` only, also when an application class
  extends the comment class (the two share the class IRI), so its part names `oa:Annotation`; the
  part of a removed comment names the class too.
- One commit can hold a comment and something else: a workflow move stored with its comment
  (`workflow/services/transitions.py`, the record states `rp:transition_comment`), and a comment
  that joins a caller's transaction (`discussion/services/discussion.py`, `_join`).
- A tenant's graphs that are not registered are fixed sets in `tenant_move.check_graphs` and
  `tenant_restore._only_minted_graphs`; `Iris._require_distinct_graphs_of` (`iri_checks.py`)
  refuses a policy under which two of them meet.
- A migration step (`migrations/services/step_operations.py`, `_STEP`, `_CLAUSE`) deletes and
  inserts in the graph `?rp_graph` it matched; it ranges over every graph but the stamps graph,
  the loaded graphs and the registry graphs.
- Each tenant has its own database; a dump is every named graph of it (`store.export_quads`).
- Supported stores: Fuseki and Oxigraph (`persistence/adapters/`); unit tests use `FakeStore`.

## Decisions

### D-1 The comment activity graph: its name and the places that treat it · DEC-3

The graph needs a name that no application graph and no other graph of the tenant can have. Its
IRI is `comment_activities(provenance) = provenance + "/comments"`, a pure function beside
`GRAPH_SUFFIX` in `iris/domain/layout.py`, with the constant `COMMENT_ACTIVITIES_SUFFIX`. Because:
one function is the single source for the scope, the checks and the migration (which computes
`IRI(CONCAT(STR(?rp_graph), "/comments"))`). So: no accessor is added to `Iris` or to the minter;
`SessionScope` gains the field `comment_activities`, derived in `SessionScope.of`.

It cannot be another graph's name, for three reasons, each tested (INV-1):

1. Under the default policy the provenance graph is `{tenant}/provenance`, and
   `{tenant}/provenance/comments` is the IRI of an aggregate only for a root whose path is
   `provenance` and whose ids can read as `comments`. The default ids cannot. For any other ids
   the check compares the name with the IRIs of the schema's own roots and refuses to start on a
   meeting, in `ServiceKit` and in a `Tenancy` built directly (D-21, D-22 of the decisions log).
2. Under a custom policy `_require_distinct_graphs_of` probes it as a fifth graph beside access,
   meta, registry and provenance, and the service refuses to start, naming the two that meet. Every
   check of `iri_checks.py` that names the provenance graph names this graph too, so it is
   checked against a minted aggregate IRI as the provenance graph is.
   A policy whose provenance graph itself ends with `/comments` is refused too: a step that
   writes to the sibling leaves out every graph that ends with the suffix (D-6), so the
   provenance graph must not.
3. Another tenant's graphs are in another database, and a restore or a move accepts only the graph
   derived from *its own* tenant's provenance graph.

Every place that lists, dumps, moves, deletes or offers graphs, and what it does:

| Place | Treatment | Proof |
|---|---|---|
| The dataset of gated SPARQL (`GatedSparql.dataset`) | never in it, for any caller, left out by its name whatever the registry lists (D-20 of the decisions log); `GRAPH <it>` finds no row because `query_within` enforces the dataset; `FROM <it>` is refused as every `FROM` is | task 1.6, task 2.10, INV-4 |
| The registry, listings, referrer and unique-key queries | not registered, so none of them sees it | task 1.7 |
| The file-key queries (`key_reads.py:17`, `tenant_sweep.py:40`) | range over every graph, this one included; no record of the toolkit states `rp:fileKey`, so it names no blob | none: code reading |
| `ApplicationDatabase.refuse_objects`, on a restore | reads every graph of the dump, this one included; it refuses a subject typed with an application-database class, and a part names its class by `rp:entity_class`, not as a type | none: code reading |
| The dump (`tenant_dump.py`) | exported with every named graph; no code change | task 1.7 |
| The restore (`_only_minted_graphs`) | accepted for the restored tenant; relay marks dropped from every graph as today | task 1.5 |
| The tenant move (`check_graphs`, `rewrite`) | accepted; its IRI and the IRIs in it move with the tenant token | task 1.4 |
| The tenant's deletion | the database is dropped | `test_delete_drops_the_comment_activity_graph_with_the_database` (task 3.10) |
| The orphan sweep (`tenant_sweep.py`) | candidates are loaded graphs only | task 1.7 |
| Migration steps | range over it as over the provenance graph (unregistered) | task 3.6 |
| The policy check | D-1 item 2 | task 1.2 |

### D-2 The placement rule · DEC-2

A record is divided so that every statement about a comment is in the comment activity graph. The
rule, on the
record's triples before skolemisation. `C` is the set of `rp:entity` values of the parts whose
class is `oa:Annotation`. A *comment part* is a part whose entity is in `C`, whatever class that part
itself has: a commit can change the class of an entity from or to `oa:Annotation`, and then both of
its parts go together (D-33). A *comment command's record* is one typed `v.POST_COMMENT` or
`v.POST_REPLY`:

1. A comment-only record, one that has parts and all of them comment parts, goes whole to the comment activity graph: every triple, the delegation
   statements included. Its home graph is the comment activity graph.
2. Otherwise the home graph is the provenance graph, and these triples, the *comment statements*,
   go to the comment activity graph:
   - every triple whose subject is a comment part;
   - every link whose object is a comment part;
   - every triple whose object is in `C`;
   - every triple whose predicate is `v.REPLIES_TO` or `v.TRANSITION_COMMENT`;
   - in a comment command's record, what the command says about itself: every type of the activity
     but `rp:Activity`, and every statement of the activity that the model's class `Activity` does
     not have, `rp:used_resource` included, with its nested values (D-35).

   All else stays: `a rp:Activity`, the times, who, the other parts and the delegation statements,
   and, in a record that is no comment command's, the other types, the other slots and a nested
   value of the served command.
3. Item 2 holds for every record that is not comment-only, one with no comment part included
   (D-34). A record with no comment part and no comment statement stays whole.

The two predicates and the two classes are one constant, `COMMENT_STATEMENTS`, in
`record_placement.py`: the toolkit's own vocabulary for comments in a record. An application's
subclass of a comment command carries the type of the toolkit's command too, so it is recognised.
What stays of a comment command's record is a list of what the class `Activity` has, so a slot that
is not known goes apart. A slot that an application adds to another command and that names a
comment of another record is not known to the toolkit and stays (RISK-8).

Because: the two halves are a partition, so reading both gives the record back (INV-2); what stays
has no node, link or statement that refers to a comment part or a comment of the record, and part
nodes are named by random UUIDs, so no name or count refers to a part kept apart. A part's version
token is a statement of the part and moves with it. What stays has the types and parts the commit
gave it for the other aggregates, unchanged (RISK-8). So: `placed(triples) -> Placement(kept, apart,
home_is_apart)` is a pure function in the new module `provenance/services/record_placement.py`,
tested as a property.

The class decides, not the comment's stored graph: an extension class shares `oa:Annotation`, and
a removed comment is recognised by the class in its part. A part with no `rp:entity_class` is not
a comment part (RISK-4). An application's own aggregate typed `oa:Annotation` is treated as a
comment: placed apart, more than the rule needs, never less.

### D-3 Part nodes keep their names · DEC-5

A reader decodes a part by its skolem IRI under the provenance graph. Both halves are skolemised
in one call, `skolemised(scope.provenance, …)`, before placement. Because: one mapping keeps a
link and its part consistent across the two graphs, and `is_skolem_of(provenance, …)` stays true
for a part in the comment activity graph, so the decoding is unchanged. So: `_record` skolemises,
then calls `placed`.

### D-4 One request writes both graphs · DEC-5

`RECORD` becomes one marked `INSERT` with a `GRAPH` block per non-empty half and the pending mark
in the home graph:

```
INSERT { GRAPH $provenance { $kept } GRAPH $comments { $apart } GRAPH $home { $id $pending_since ?now } }
WHERE { $marked BIND (NOW() AS ?now) }
```

An empty half has no block (the builder fills `$kept_block` and `$apart_block`, each empty or a
whole `GRAPH … { … }`). It stays one operation of the commit's one update request, so the store's
transaction covers both graphs.

`ID_FREE`, `RECORDED` and `ID_TAKEN` look in both graphs. They keep their one parameter
`$provenance` and derive the second name inside the template from `COMMENT_ACTIVITIES_SUFFIX`:

```
ID_TAKEN = ASK { GRAPH ?home { $id ?p ?o }
                 FILTER (?home IN ($provenance, IRI(CONCAT(STR($provenance), "/comments")))) }
```

`ID_FREE` and `RECORDED` take the same `GRAPH ?home … FILTER` form. Because: an id is in use when either graph has a statement about it (a mixed record has
statements in both, a comment-only record in the second only), and the five call sites
(`commit_request.py` three, `commit_refusals.py`, `outbox.py`) stay as they are.

### D-5 Reads match each pattern in either graph · DEC-5

A reader must get the whole record whichever graph holds each statement. In every query of
`outbox.py`, each group of triple patterns that D-2 keeps together gets its own graph variable
bound by `VALUES ?gN { $provenance $comments }`. The groups: the selecting statement; the type;
the start time; the relay mark; the activity's own statements; a link with its part.
`READ_ACTIVITIES` becomes:

```
SELECT DISTINCT ?activity ?s ?p ?o WHERE {
  VALUES ?g1 { $provenance $comments } GRAPH ?g1 { ?activity $predicate $object }
  VALUES ?g2 { $provenance $comments } GRAPH ?g2 { ?activity a $type }
  $of_entity
  { VALUES ?g3 { $provenance $comments } GRAPH ?g3 { ?activity ?p ?o } BIND (?activity AS ?s) }
  UNION { VALUES ?g4 { $provenance $comments } VALUES ?link { $generation $invalidation }
          GRAPH ?g4 { ?activity ?link ?s . ?s ?p ?o } }
  FILTER (?p NOT IN ($plumbing))
}
```

with `_OF_ENTITY` as `VALUES ?g5 {…} GRAPH ?g5 { ?activity $generation ?of_part . ?of_part
$p_entity $entity }`. `READ_HISTORY`, `READ_PENDING` and `READ_RELAYED` change the same way; in
`READ_HISTORY` the inner query selects by link and part in one graph and reads the start in
another, and its order and page are unchanged. `READ_RELAYED_AT` and `MARK_ACTIVITY` bind one
`?home` by `VALUES` and read or replace the mark in the graph that holds it.

Because: these forms use only `VALUES` and `GRAPH ?variable`, which the three store
implementations already run in this code base; a `FROM` clause is not used, as the in-memory
store's handling of it is not proven here. The reads work on a tenant in either layout, so the
reads are delivered before the write (tasks, stage 2). So: the methods of `Outbox` keep their
signatures and results; only query texts and their filling change.

### D-6 A step may insert into a sibling graph · DEC-4

`MigrationStep` gains the optional slot `insert_into_sibling`, a string matching
`^/[a-z][a-z0-9-]*$`. With it, the step's request differs in three places:

- the insert clause is `INSERT { GRAPH ?rp_sibling { <insert_pattern> } }`;
- the `WHERE` adds `BIND (IRI(CONCAT(STR(?rp_graph), "<suffix>")) AS ?rp_sibling)` and
  `FILTER (!STRENDS(STR(?rp_graph), "<suffix>"))`, so the step never matches in a sibling it
  writes to;
- the `MINUS` that leaves out loaded graphs leaves out every registered graph (its kind is a
  variable), so the step matches only graphs the registry does not list. It reads the registry graph
  of the database only, `MINUS { GRAPH <registry> { ?rp_graph rp:kind ?rp_listed } }`, and the
  registry is left out by `FILTER (?rp_graph != <registry>)`: what another graph states of `rp:kind`
  does not steer a step (D-48). The caller passes the registry's IRI (D-54); with none, for the
  system database, which has no registry graph, any graph is read, as in a step without the slot.

Without the slot the request text is the same byte for byte (golden test on `1__2.yaml` and
`2__3.yaml`). Because: a sibling by suffix is all this change needs; reading only unregistered
graphs means no application aggregate can lose a statement to a sibling. The delete clause still
deletes in `?rp_graph`. The slot is refused on a step with no `insert_pattern`.

### D-7 The migration from 3 to 4 · DEC-6

`rdf_persistence/model/migrations/3__4.yaml` holds ten steps, each with
`insert_into_sibling: /comments` and the same pattern to delete and to insert. They follow D-2 as
amended by D-33 to D-35 (D-39). *Comment-only* below is the pattern: the activity has a part of
class `oa:Annotation`, and has no part without `rp:entity_class oa:Annotation`. The second half is a
`MINUS` over the activities with a part of that class only, so a record with no comment is compared
with no other (D-50); it does not ask for the type `prov:Activity`, as `placed` does not. The order
matters, because each step reads what the earlier ones left in place. Step 1 takes away the comment
parts of another class, so after it a comment part is one of class `oa:Annotation`; those stay in
place until step 10, so the comment-only test reads the same in steps 2 to 5:

| # | Moves | Matched by |
|---|---|---|
| 1 | every comment part that is not itself of class `oa:Annotation`, with its link (D-33) | `?a ?link ?part . ?part rp:entity ?c ; ?p ?o . ?a ?link2 ?other . ?other rp:entity ?c ; rp:entity_class oa:Annotation`, `?part` without that class; moved: `?a ?link ?part . ?part ?p ?o` |
| 2 | the delegation node of a comment-only record, with the link from its agent | `?agent prov:qualifiedDelegation ?node . ?node prov:hadActivity ?a ; ?p ?o`, `?a` comment-only |
| 3 | every statement naming a comment, of any record | `?part rp:entity ?c ; rp:entity_class oa:Annotation . ?s ?p ?c`, `?p` not `rp:entity` |
| 4 | the nested values of a comment-only record | `?a ?p ?n . ?n ?q ?o`, `?a` comment-only, `?p` no link to a part, `?n` a skolem IRI, `CONTAINS(STR(?n), "/.well-known/genid/")`, that no link to a part and no `prov:qualifiedDelegation` names (D-49) |
| 5 | every own statement of a comment-only record: types, times, who, slots, relay mark, links | `?a ?p ?o`, `?a` comment-only |
| 6 | the nested values of what a comment command's record says of the command (D-35) | `?a a prov:Activity , ?t ; ?p ?n . ?n ?q ?o`, `?t` one of `rp:PostComment` and `rp:PostReply`, `?p` none of the predicates that stay, `?n` as in step 4 |
| 7 | what that record says of the command: every type but `prov:Activity`, and every other statement but those that stay | `?a a ?t ; ?p ?o`, `?t` as in step 6, `?p` none of the predicates that stay, and not `a prov:Activity` |
| 8 | every remaining statement with the predicate `rp:replies_to` or `rp:transition_comment` | `?s ?p ?o`, `?p` one of the two |
| 9 | every remaining link to a comment part | `?a ?link ?part . ?part rp:entity_class oa:Annotation` |
| 10 | every comment part | `?part rp:entity_class oa:Annotation ; ?p ?o` |

The *predicates that stay* are those of `v.SESSION_FILLED_PREDICATES`, the two links included, and
the relay marks of `v.RELAY_PLUMBING`: a stored record carries its mark, which stays in its home
graph (INV-5), where `placed` sees a record before it is marked.

Step 3 moves a statement naming a comment whatever record it belongs to: more than D-2 asks of a
new record, never less. Steps 4 and 6 reach one level of nesting; a value nested deeper stays
(RISK-8), and so does a part or a delegation of another record that a slot names (D-49). Step 6
comes before steps 7 and 8, which take away the statements it follows. A step
says "without" by `MINUS`: with `FILTER NOT EXISTS` the in-memory run of `migrate_dataset`
selects other statements in step 1 than a store does. No `FILTER` names `?rp_graph`: inside
`GRAPH ?rp_graph` the engines do not agree on its value there.

The statement `agent prov:actedOnBehalfOf user` names no activity and no comment and is shared by
records; it stays, where a new comment-only record writes it to the
comment activity graph (D-2 item 1): the one difference between a migrated and a new record, and
no reader of `Outbox` reads that statement. The result, read through D-5, decodes to the same
activities as before the migration (INV-3).

Running again: the steps, the rotation and the stamp move are one guarded request per database,
which a store runs as one transaction. A database already at 4 matches no step (the stamp guard).
A run stopped between two databases leaves each either at 3 or at 4; a tenant at 3 is set aside
by the service (`Tenancy.behind`) until the migration runs again. A dump at 3 is migrated in
memory on restore by the same request (`migrate_dataset`); a failed restore keeps nothing.

### D-8 Upgrade and way back · DEC-6

Upgrade, in `reference/upgrade-notes.adoc`: dump each tenant; install the version; run the
migration as for every schema version; a tenant not migrated is not served.

The start-up stamps every database the toolkit keeps at 4: the system database, the application
database and each tenant database (`tenancy/services/migration_runner.py`); an earlier version
refuses a database stamped 4. Way back, two stated ways:

1. Install the earlier version on an empty store and restore into it the dumps taken before the
   upgrade. Writes made since are lost.
2. With the service stopped, run the two shipped updates, then start the earlier version:
   `docs/modules/ROOT/examples/merge-comment-activities.ru` on each tenant database copies every
   statement of the comment activity graph into the provenance graph and drops the comment
   activity graph; `docs/modules/ROOT/examples/stamp-toolkit-3.ru` on every database the toolkit
   stamps (system, application, each tenant) sets the toolkit's stamp back to 3. Nothing is lost,
   because the two graphs are a partition of the records (INV-2). Version tokens rotated by the
   migration stay rotated. A test runs both after the migration and compares with the datasets
   before.

A dump made at 4 is refused by an earlier service, by its stamp, as for every schema version.

### D-9 The final public text · DEC-1

| Where | Final text |
|---|---|
| `howto/gated-sparql.adoc`, the paragraph "The endpoint shows nothing the HTTP API hides" | kept, followed by: "Comments, and the activities on them, are not offered at all." |
| the same page, section "What a query reaches", after the paragraph on the provenance graph | "Comment activities are kept in a graph of their own, which gated SPARQL does not offer. A query finds who created or moved a book, and nothing on who commented, when or on what; of a move stored with a comment it finds the move, without the comment. A comment's activities are read from the event stream." |
| `rp-sparql-surface`, Purpose (set at archive) | "Let a caller who may read a whole tenant query it in SPARQL, without reaching anything the HTTP API hides, a comment or a comment activity." |
| `rp-sparql-surface`, requirement "Gated SPARQL shows nothing the HTTP API hides" | the delta in `specs/rp-sparql-surface/spec.md`: the requirement also says that no answer holds a comment's IRI, and a new requirement says that gated SPARQL offers no comment activity |
| `tests/feature/surface_parity.feature`, title | kept |
| the same file, the scenario on the provenance graph and the event stream | renamed "the provenance graph shows a reader the activities on books that the event stream replays"; its last steps become: SPARQL and the event stream name the same activities on books; SPARQL names no activity on a comment; the event stream names the comment's activity; SPARQL and the event stream name the same users of the books |

### D-10 The order of delivery

Three stages, each a branch and a pull request into `develop`. Stage 2 delivers the reads before
the write, so that every commit of the branch reads a tenant in either layout. No release is cut
before stage 3 is merged: a release holds the write and the migration together, and the next
release waits for this change (the owner, 2026-12-29).

## Algorithm / approach

Worked example 1, a comment-only record (a reply posted through a service agent). Before
placement:

```
<act> a rp:Activity, rp:PostReply ; prov:startedAtTime … ; rp:associated_with <ada> ;
      rp:used_resource <book1> ; rp:replies_to <c1> ; rp:service_agent <svc> ; rp:generations _:g .
_:g a rp:Generation ; rp:entity <c2> ; rp:entity_version "v" ; rp:entity_class oa:Annotation .
<svc> prov:actedOnBehalfOf <ada> ; prov:qualifiedDelegation _:d .
_:d a prov:Delegation ; prov:agent <ada> ; prov:hadActivity <act> .
```

Placement: all of it, and the pending mark, in the comment activity graph; nothing in the
provenance graph.

Worked example 2, a mixed record (a move stored with its comment):

```
<act> a rp:Activity, rp:Transition ; … ; rp:transition_comment <c3> ;
      rp:generations _:g1, _:g2 ; rp:invalidations _:i1 .
_:g1 … rp:entity <book1> ; rp:entity_class <Book> .     _:i1 … rp:entity <book1> ; rp:entity_class <Book> .
_:g2 … rp:entity <c3> ; rp:entity_class oa:Annotation .
```

Provenance graph: `<act>` with its types, times, who, `rp:generations <g1>`, `rp:invalidations
<i1>`, the two book parts and the pending mark. Comment activity graph: `<act>
rp:transition_comment <c3>`, `<act> rp:generations <g2>` and the statements of `<g2>`. Read
through D-5, `<act>` decodes with both generations and its comment, as today.

Worked example 3, a record with no comment part: unchanged.

Worked example 4, a reply served in a transaction that also replaces a book. The record is typed
`rp:Activity` and `rp:PostReply`, states `rp:replies_to <c1>` and `rp:used_resource <book1>`, and
has a generation and an invalidation of `<book1>` and a generation of `<c4>`. Provenance graph:
`<act> a rp:Activity`, the times, who, the two book parts with their links, the pending mark.
Comment activity graph: `<act> a rp:PostReply`, `<act> rp:replies_to <c1>`, `<act>
rp:used_resource <book1>`, the link to the part of `<c4>` and that part.

Worked example 5, a replacement that changes the class of `<x1>` from `<Book>` to `oa:Annotation`,
beside a replaced `<book1>`. Both parts of `<x1>`, the invalidation of class `<Book>` and the
generation of class `oa:Annotation`, go apart whole with their links; the parts of `<book1>` stay.

Retry. A commit is one update request: it is sent again only by the caller, under a new marker,
and the id check sees both graphs. Marking a record relayed or failed is safe to repeat: the
second run finds no pending mark and changes nothing. The migration is safe to run again (D-7).
The way-back update is safe to repeat: copying is idempotent and the drop of a missing graph is
silent (`DROP SILENT`).

## Invariants

| Id | Invariant | Kind | Example (holds; breaks) | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | For every tenant under an accepted policy, the comment activity graph's IRI differs from the tenant's access, meta, registry, provenance and stamps graphs and is no aggregate IRI, aggregate graph or loaded graph the policy mints | state | `{t}/provenance/comments` beside `{t}/provenance`; a policy whose meta template is `{tenant}/provenance/comments` | create: none (settings are checked at start) · update: none · replace: none · delete: none · import: a dump naming it for another tenant · internal: a changed policy | `iris/services/iri_checks.py`, `tenancy` graph sets | property over generated policies and tenants (task 1.2); refused dump (task 1.5) |
| INV-2 | For every record, `kept` and `apart` are disjoint and together equal the record; `kept` has no triple whose subject or object is a comment part or a comment of the record and no comment statement of D-2; for a comment-only record `kept` is empty | state | example 2 above; `<act> rp:transition_comment <c3>` left in the provenance graph | create: the commit · update: none (a record is written once) · replace: none · delete: none · import: restore and move carry what is stored · internal: the migration | `provenance/services/record_placement.py` | property over generated records (task 2.2); the commit (task 2.9); the migration, then restore and move of the divided tenant (task 3.6) |
| INV-3 | The activities decoded through `Outbox` from the two graphs equal the activities decoded from the same records kept whole in one graph | history | example 2 decodes with two generations; a link in one graph and its part unread in the other | create: the commit · update: a relay mark · replace: none · delete: none · import: restore, move · internal: the migration | `persistence/services/outbox.py` | golden files of the baseline over stream, subscription, history and bus (task 2.1); both stores (task 2.11); a relay mark (task 2.5); after migration, restore and move (task 3.6) |
| INV-4 | No dataset of gated SPARQL holds the comment activity graph, and no answer holds a statement of it | state | a reader of the whole tenant gets the book activities only; the graph appended beside the provenance graph | create: none · update: none · replace: none · delete: none · import: none (the dataset goes by the graph's name) · internal: a change to `GatedSparql.dataset` | `api/services/gated_sparql.py` | every kind of caller, `GRAPH` and `FROM` naming it (tasks 1.6, 2.10) |
| INV-5 | An activity IRI belongs to at most one record across the two graphs, and a record has at most one relay mark, in its home graph | state | a second commit with a taken id is refused whichever graph holds the first; a mark written in both graphs | create: the commit's id guard · update: `mark_relayed`, `mark_failed` · replace: none · delete: none · import: restore drops marks in every graph · internal: the migration moves a mark with its record | `write_request.py`, `outbox.py` | id taken in the second graph (task 2.6); marks (task 2.5); marks dropped on restore (task 1.5); one mark in the home graph after the migration (task 3.6) |
| INV-6 | In a tenant at version 4 the provenance graph has no comment part, no link to one and no statement whose object is a comment named by one; migrating twice equals migrating once | state | the fixture after `3__4`; a comment part left behind by a step run out of order | create: the commit (INV-2) · update: none · replace: none · delete: none · import: a restore of a dump at 3 migrates first · internal: the migration | `model/migrations/3__4.yaml` | task 3.6, on `FakeStore`, Fuseki and Oxigraph and through `migrate_dataset` |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A policy under which the comment activity graph meets another graph or a minted IRI | `_require_distinct_graphs_of` at start | the service refuses to start; the message names both |
| A policy whose provenance graph ends with `/comments` | the same check | the service refuses to start; the message names the template |
| The store fails during a commit | the update request fails | one request, one transaction: neither graph is written; the caller's error is as today |
| A commit whose answer is lost | `RECORDED` in either graph | confirmed as today |
| The store fails while the confirmation is read | `_settled` reads it once more, with the same patterns, so in either graph | as today: the second reading answers, or `CommitUnconfirmed` |
| An activity id already used by a record in either graph | `ID_FREE` in the guard, `ID_TAKEN` after | refused as today |
| Marking a record whose home is the comment activity graph | `MARK_ACTIVITY` binds the home | the mark is replaced there; a second run changes nothing |
| A record with a part that has no class | D-2 | not a comment part: it stays (RISK-4) |
| A restore of a dump at 3 | the stamp | migrated in memory, then the graph set is checked |
| A dump holding a comment activity graph of another tenant, or a graph with the suffix under another graph | `_only_minted_graphs` | refused: `InvalidBody` naming the graph |
| A dump at 4 given to an earlier service | the stamp | refused, as for every newer version |
| The migration stops between two databases | the stamp of each | tenants at 3 are set aside; run again |
| The migration runs on a database at 4 | the stamp guard | no step matches |
| A step file whose `insert_into_sibling` breaks the pattern, or that has no insert pattern | loading the file | refused, naming the step |
| A query naming the graph with `GRAPH` | the enforced dataset | no row |
| A query naming the graph with `FROM` | the client query check | refused as every `FROM` |
| The way-back update run twice | none needed | same result |

## Risks / Trade-offs

- **RISK-1** The code index rates a change to `Outbox` CRITICAL by the number of its readers (3
  direct, 451 in all; index 1429 commits behind, the lead re-reads it at stage 2's start).
  Likelihood of a regression: medium; impact: high (events, history). Mitigation: no signature or
  result changes; the golden files of task 2.1 are taken before any edit; the existing suites of
  events, history and comments pass unchanged; both stores in task 2.11. Accepted by the owner
  on 2026-12-29.
- **RISK-2** Reads over two graphs cost more. Likelihood: medium; impact: low. Mitigation: task 2.11
  measures, in one run on each store, `Outbox.history` and `Outbox.pending_activities` over 500
  records divided across the two graphs against the same records whole in one graph, and asserts
  at most three times the time; a higher factor goes to the owner.
- **RISK-3** A store or the in-memory dataset treats `VALUES` with `GRAPH ?g` differently.
  Likelihood: low; impact: high. Mitigation: task 2.3 is the first read task and runs its test on
  `FakeStore`, and task 2.11 on Fuseki and Oxigraph; a difference stops the stage and goes to the
  lead.
- **RISK-4** A stored part of a comment without `rp:entity_class` would stay in the provenance
  graph. Likelihood: low (the commit writes the class of what it stores); impact: medium.
  Mitigation: the upgrade note gives the operator this query, to run on each tenant database of
  the store, and on the application database if there is one (D-46), before the upgrade, with the
  provenance graph's IRI filled in:
  `SELECT (COUNT(?part) AS ?n) WHERE { GRAPH <provenance> { ?a rp:generation|rp:invalidation
  ?part . FILTER NOT EXISTS { ?part rp:entityClass ?class } } }`. A count above zero goes to the
  maintainers before upgrading. The query counts parts with no class; it cannot say which of
  them are about a comment.
- **RISK-5** A release cut between stage 2 and stage 3 would write the new layout with no
  migration for stored records. Mitigation: D-10; the stage 2 pull request says so in its body.
- **RISK-6** Scope trap: making the placement general (a configurable class list, a graph per
  kind of record). Not done: one class, one graph.
- **RISK-7** A migration of a large provenance graph runs long, as one request. Likelihood:
  medium; impact: medium. Accepted by the owner on 2026-12-29: as for every migration; the upgrade note says to plan the
  time.

- **RISK-8** The rule covers the toolkit's own vocabulary and the comments of the record. Three
  things stay in the provenance graph by design: the parts a mixed record has for its other
  aggregates and, unless it is a comment command's record (D-35), its types, as the commit gave
  them; a slot of an application's own command that names a
  comment of another record; in a migrated comment-only or comment command's record (D-39), a value
  nested deeper than one level. Likelihood: low for the second and third (no toolkit command has either); impact: low.
  Accepted by the owner on 2026-12-29; the how-to states the rule in the terms of D-9.

## Open Questions

None. The owner accepted the plan on 2026-12-29: INV-6 confirmed, RISK-1, RISK-7 and RISK-8
accepted.
