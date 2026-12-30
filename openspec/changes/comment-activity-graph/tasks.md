> Derives from: EPIC `comment-activity-graph` (`proposal.md`); design: `design.md`.

Three stages, each a branch off `develop` and a pull request into it, in this order (D-10). Sizes
are estimated added lines outside tests and docs: stage 1 about 30, stage 2 about 130 (the
riskiest: it holds task 2.9), stage 3 about 70. No two stages merge: stage 2 holds the riskiest
task.

For all stages:

- The facts of the code in `design.md` (Context) and in the tasks were read on `develop` at
  `589e1bde6` and checked again at `d3df8c7c2` on 2026-12-30 (`evidence/decisions-log.md`). If
  other changes land before stage 1 starts, the lead checks each named file, symbol and line
  again and corrects the plan first.
- The next release waits for this change: no release is cut before stage 3 is merged (D-10).

- Tests first, red then green, by `uv run pytest <file>`; `make lint`. Tests follow
  `develop/testing.adoc`; each scenario of `specs/` traces to a test, and the lead adds the rows
  to `tests/audit/scenario-map.csv` at each stage close.
- Predicates and classes are the constants of `rdf_persistence/schema/services/vocabulary.py`
  (`v.HAS_GENERATION`, `v.HAS_INVALIDATION`, `v.ENTITY`, `v.ENTITY_CLASS`, `v.ANNOTATION`,
  `v.RELAY_PLUMBING`); a task never writes such an IRI by hand, except in `3__4.yaml`, where a
  step file takes full IRIs.
- GitNexus `impact`, read on an index 1429 commits behind `develop`; the lead reads each again on
  a fresh index at the stage's start, and HIGH or CRITICAL goes to the owner:
  `Outbox` upstream CRITICAL (3 direct, 451 in all), RISK-1, accepted by the owner on 2026-12-29 · `CommitRequest.send` no caller resolved · `check_graphs` LOW (1 direct) ·
  `Iris._require_distinct_graphs_of` LOW (1 direct, 2 in all) · `step_operations.operations` not
  in the index.
- Tests this plan rewrites, each with its lane and what it still proves in its task: the
  scenario of task 2.10 (lane `feature`: gated SPARQL and the event stream name the same
  activities and users of books); the five files of tasks 2.7 and 2.8, which look into the stored
  graphs and now read both; the four files of tasks 3.1 and 3.2 and line 369 of the integration file of task 3.6, which
  pin the toolkit's version. No test is moved or removed, and
  no expectation on what an event, a history or a comment read gives changes.

## 1. Stage 1: the graph has a name and every place treats it (`feature/comment-activity-graph-1`)

- [x] 1.1 Name the comment activity graph · D-1 · DEC-3 · small 6
  Files: `rdf_persistence/iris/domain/layout.py`, `tests/unit/iris/test_layout.py`
  Steps: 1. Write the test: `comment_activities("https://e.org/t/provenance")` is
  `…/provenance/comments`; under the default policy the result for a minted tenant is no
  aggregate, aggregate graph or loaded graph. 2. Add `COMMENT_ACTIVITIES_SUFFIX = "/comments"`
  and `comment_activities(provenance: str) -> URIRef`.
  Reuses: `GRAPH_SUFFIX` and `skolem_iri` in the same module, as the form to follow.
  Keep: `LAYOUT_WORDS` and every existing function. Done when: the test file is green.

- [x] 1.2 Refuse a policy under which the name meets another · D-1 · DEC-3 · small 8
  Files: `rdf_persistence/iris/services/iri_checks.py`, `tests/unit/iris/test_iris_policy.py`
  Steps: 1. Write the tests: a policy whose meta template gives `{tenant}/provenance/comments` is
  refused and the message names both graphs; a policy whose provenance template gives a graph
  that ends with `/comments` is refused and the message names the template; a Hypothesis property over tenant ids and the
  accepted example policies of the file holds INV-1. 2. Add the graph to the probe list of
  `_require_distinct_graphs_of` and to every other check of the module that names the provenance
  graph.
  Reuses: `_require_distinct_graphs_of`.
  Keep: the wording of the existing refusals. Done when: the test file is green.

- [x] 1.3 Carry the name in the session scope · D-1 · small 4
  Files: `rdf_persistence/persistence/services/session_scope.py`, `tests/unit/persistence/test_session_scope_unit.py`
  Steps: 1. Write the test: `SessionScope.of(…).comment_activities` equals
  `comment_activities(scope.provenance)`. 2. Add the field, filled in `SessionScope.of`.
  Reuses: the `provenance` field, as the form.
  Keep: every other field. Done when: the test is green.

- [x] 1.4 Let a tenant move carry the graph · D-1 · small 3
  Files: `rdf_persistence/tenancy/services/tenant_move.py`, `tests/unit/tenancy/test_tenant_move.py`
  Steps: 1. Write the tests: a dataset with statements in the tenant's comment activity graph
  passes `check_graphs`; after `rewrite` the graph and the IRIs in it carry the new tenant; a
  graph `<aggregate graph>/comments` is refused. 2. Add the graph to `minted`.
  Reuses: `check_graphs`.
  Keep: the refusals of the default graph and of foreign graphs. Done when: the tests are green.

- [x] 1.5 Let a restore accept the graph · D-1 · small 3
  Files: `rdf_persistence/tenancy/services/tenant_restore.py`, `tests/unit/tenancy/test_inv_4_restore.py`
  Steps: 1. Write the tests: a dump with the restored tenant's comment activity graph is
  accepted; one with the comment activity graph of another tenant is refused with `InvalidBody`
  naming the graph; a relay mark in the graph is gone after the restore. 2. Add the graph to the
  set of `_only_minted_graphs`.
  Reuses: `_only_minted_graphs`; the mark drop of `tenant_dump._migrated`, unchanged.
  Keep: the icontract of INV-4 of the restore. Done when: the tests are green.

- [x] 1.6 Pin that gated SPARQL never offers the graph · D-1 · DEC-1 · small 0
  Files: `tests/unit/api/test_gated_sparql.py`
  Steps: 1. Seed statements in the comment activity graph of the test tenant. 2. Assert, for each
  kind of caller the file already has (nothing hidden, one aggregate hidden, a reader of one
  class): `dataset()` does not hold the graph; `GRAPH <it> { ?s ?p ?o }` gives no row; a query
  with `FROM <it>` is refused with the existing message.
  Reuses: the callers and helpers of the file.
  Keep: `gated_sparql.py` unchanged. Done when: the new tests are green with no production edit.

- [x] 1.7 Pin the places that carry or ignore the graph · D-1 · small 0
  Files: `tests/unit/tenancy/test_tenant_dump.py`, `tests/unit/tenancy/test_comment_activity_graph_places.py` (new)
  Steps: 1. In the dump test: a dump of a tenant with statements in the graph holds them. 2. In
  the new file: a listing of every served class, the referrers of an aggregate and the orphan
  sweep's candidates are the same with and without statements in the graph.
  Reuses: the fixtures of `tests/unit/tenancy/conftest.py`.
  Keep: no production edit. Done when: both files are green.

## 2. Stage 2: a record is read and written across the two graphs (`feature/comment-activity-graph-2`; after stage 1)

The reads (2.3 to 2.8) come before the write (2.9), so every commit of the branch reads a tenant
in either layout. The pull request body says: no release before stage 3 (RISK-5).

- [x] 2.1 Take the golden files of the baseline · D-5 · DEC-5
  Files: `tests/feature/test_record_parity.py` (new), `tests/feature/golden/record_parity/` (new, written by the test's first run)
  Steps: 1. Before any production edit of the stage, write a test that, on the toy library,
  posts a comment, a reply and a removal, moves a book with a comment, lets a comment join
  another commit, and creates a book; then decodes the activities from the event stream replay,
  the subscription, the history of the book and of the comment, and the message bus. 2. Write the
  decoded activities as sorted N-Triples per channel, with ids, times, part nodes and version
  tokens replaced by stable labels, and commit them as golden files. 3. The test compares with
  the golden files.
  Reuses: the worlds of `tests/feature/test_events.py` and `tests/relay_helpers.py`.
  Keep: the golden files unchanged for the rest of the change. Done when: the test is green on
  the stage's base commit and stays green after each later task.

- [x] 2.2 Place the triples of a record · D-2 · D-3 · DEC-2 · small 35
  Files: `rdf_persistence/provenance/services/record_placement.py` (new), `tests/unit/provenance/test_record_placement.py` (new)
  Steps: 1. Write the tests: worked examples 1 to 3 of the design; a comment command served with a book's replacement leaves no `v.POST_COMMENT`,
  `v.POST_REPLY`, `v.REPLIES_TO` or `v.TRANSITION_COMMENT` statement in `kept`; a nested value of
  a mixed record stays and of a comment-only record goes; a part with no class stays; an
  application aggregate typed `v.ANNOTATION` is placed apart; a Hypothesis property over
  generated records holds INV-2. 2. Write `placed(triples) -> Placement(kept, apart,
  home_is_apart)`.
  Reuses: new, because `provenance.py` builds a record and no module divides one.
  Keep: `activity_triples` and `_delegation_triples` unchanged; the module imports no adapter.
  Done when: the test file is green.

- [x] 2.3 Read records by statement, pending and relayed from both graphs · D-5 · DEC-5 · small 30
  Files: `rdf_persistence/persistence/services/outbox.py`, `tests/unit/persistence/test_outbox_two_graphs.py` (new)
  Steps: 1. Write the tests on `FakeStore`: seed worked examples 1 and 2 already divided, and
  example 3; `activities`, `pending_activities` and `relayed_since` return the same graphs as for
  the same records seeded whole in the provenance graph; `activities` selects a mixed record by
  a statement kept apart. 2. Change `READ_ACTIVITIES`, `_OF_ENTITY`, `READ_PENDING` and
  `READ_RELAYED` to the form of D-5 and fill `comments` from the scope.
  Reuses: `_grouped`, `fill`, `term`.
  Keep: every signature and result of `Outbox`; the order of patterns that starts from the
  selecting statement. Done when: the new file and `tests/unit/activity_helpers.py`'s users in
  `tests/unit/persistence/` are green. A different answer of `FakeStore` for `VALUES` with
  `GRAPH ?g` stops the stage (RISK-3).

- [x] 2.4 Read the history from both graphs · D-5 · small 12
  Files: `rdf_persistence/persistence/services/outbox.py`, `tests/unit/persistence/test_outbox_two_graphs.py`
  Steps: 1. Write the tests: the history of the book holds the mixed record with both
  generations; the history of the comment holds its comment-only records and the mixed record;
  the page order and the `limit` and `offset` are as for whole records. 2. Change `READ_HISTORY`.
  Reuses: task 2.3's form.
  Keep: the order by start then IRI, with an unbound start first. Done when: the tests are green.

- [x] 2.5 Mark a record in its home graph · D-5 · small 10
  Files: `rdf_persistence/persistence/services/outbox.py`, `tests/unit/persistence/test_outbox_two_graphs.py`
  Steps: 1. Write the tests: `mark_relayed` and `mark_failed` on a comment-only record replace
  the mark in the comment activity graph and write none in the provenance graph; a second call
  changes nothing; the time of relay reads back. 2. Change `MARK_ACTIVITY` and `READ_RELAYED_AT`.
  Reuses: task 2.3's form.
  Keep: nothing happens for a record that is not pending. Done when: the tests are green.

- [x] 2.6 Look for an activity id in both graphs · D-4 · small 8
  Files: `rdf_persistence/persistence/services/write_request.py`, `tests/unit/persistence/test_record_two_graphs.py` (new)
  Steps: 1. Write the tests: with a comment-only record stored, a commit under the same id is
  refused by the guard, `ID_TAKEN` answers yes and `RECORDED` confirms; with no record, as
  today. 2. Change `ID_FREE`, `RECORDED` and `ID_TAKEN` to the form of D-4, the suffix taken from
  `COMMENT_ACTIVITIES_SUFFIX`.
  Reuses: the three templates; their one parameter stays.
  Keep: `commit_request.py`, `commit_refusals.py` and `outbox.py` unchanged by this task. Done
  when: the tests and `tests/unit/persistence/test_commit_refusals_unit.py` are green.

- [x] 2.7 Let the unit tests of comments and moves read a record from both graphs · D-5 · small 0
  Files: `tests/unit/discussion/test_collaboration_discussion.py`, `tests/unit/discussion/test_comment_in_transaction.py`, `tests/unit/workflow/test_collaboration_workflow.py`
  Steps: 1. Where a test reads the stored provenance graph to find a record (`stored_graph(store,
  PROVENANCE)` at lines 235, 254, 271, 281 and 287 of the first file, the last two so that
  "nothing was stored" counts both graphs, and 183 of the second;
  `provenance_of` at line 79 of the third), read the provenance graph and the comment activity
  graph together, as one graph.
  Reuses: `comment_activities` (task 1.1).
  Keep: every assertion on what the record says. Lane: `unit`; each still proves what the record
  of a comment or a move states. Done when: the three files are green before and after task 2.9.

- [x] 2.8 Let the bus and the IRI policy tests read a record from both graphs · D-5 · small 0
  Files: `tests/unit/messaging/test_messagebus_wiring.py`, `tests/feature/test_iri_policy.py`
  Steps: 1. Change the helper `provenance` used at line 312 of the first file and `_provenance`
  at line 246 of the second to read the two graphs together.
  Reuses: `comment_activities` (task 1.1).
  Keep: `tests/feature/iri_policy.feature` and every assertion. Lanes: `unit` and `feature`; they
  still prove the bus wiring and that each activity IRI follows the policy. Done when: both
  files are green before and after task 2.9.

- [x] 2.9 Write a record across the two graphs · D-2 · D-3 · D-4 · DEC-2
  Files: `rdf_persistence/persistence/services/write_request.py`, `rdf_persistence/persistence/services/commit_request.py`, `tests/unit/persistence/test_record_two_graphs.py`
  Steps: 1. Write the tests: after posting a comment the provenance graph has no statement of
  the record and the comment activity graph has all, the pending mark included; after a move
  with a comment the provenance graph has no triple with the comment or its part as subject or
  object and no comment statement of D-2; after a comment command served in a transaction that
  also replaces a book, the provenance graph has the record without `rp:PostComment` and without
  `rp:replies_to`; a commit with no comment writes the provenance graph only; the request holds
  one `INSERT` for the record. 2. Change `RECORD` to the form of D-4. 3. In `_record`, skolemise
  once, call `placed`, fill the blocks.
  Reuses: `skolemised`, `triples_block`, `placed` (task 2.2).
  Keep: one update request per commit; `_own_triples`; the marker; `_settled` and `_confirmed`,
  which read the record through the templates of task 2.6. Done when: the tests, task
  2.1's golden test, `tests/unit/discussion/`, `tests/unit/workflow/` and
  `tests/unit/messaging/` are green. Tasks 2.9 and 2.10 are one commit: the scenario of task 2.10
  is red between them.
  About 30 added lines; not small: it is the riskiest task.

- [x] 2.10 State the rule in the surface feature · D-9 · DEC-1
  Files: `tests/feature/surface_parity.feature`, its step file `tests/feature/test_surface_parity.py`, `tests/unit/api/test_gated_sparql.py`
  Steps: 1. Rename and rewrite the scenario as D-9 gives it. 2. Add the steps. 3. In the unit
  test, with records written by task 2.9 (a comment for everyone, a reply, a removal, a move
  with a comment, a comment command served with a book's replacement): for each kind of caller
  no answer holds a comment's IRI.
  Reuses: the steps of the scenario "the audit names the users who changed books".
  Keep: the feature's title and its other scenarios. Done when: both files are green, in the
  commit of task 2.9.

- [x] 2.11 Prove the layout on Fuseki and Oxigraph · D-4 · D-5 · DEC-5
  Files: `tests/integration/store/test_comment_activity_graph.py` (new)
  Steps: 1. Under the shared store fixture's ids `fuseki` and `oxigraph`: commit worked examples
  1 to 3 through a session; assert the placement in the two graphs, the read back through
  `Outbox` (INV-3), the marks (INV-5), a taken id, and `query_within` over a dataset without the
  comment activity graph finding no statement of it. 2. Measure, in the same run on each store,
  `Outbox.history` and `Outbox.pending_activities` over 500 records divided across the two graphs
  and over the same records whole in the provenance graph; assert at most three times the time
  (RISK-2).
  Reuses: `tests/integration/store/sessions.py`.
  Keep: `test_history.py` green. Done when: the lead's `make test-containers` is green.

## 3. Stage 3: stored records follow, and the public text (`feature/comment-activity-graph-3`; after stage 2)

- [ ] 3.1 Read the toolkit's version from the chain in the tests that pin it · D-7 · small 0
  Files: `tests/unit/tenancy/test_restore_across_versions.py`, `tests/unit/core/test_tenant_store_name.py`, `tests/unit/api/test_service_migrations.py`
  Steps: 1. Replace `RUNNING_TOOLKIT_VERSION = "3"` (line 61 of the first file) by
  `TOOLKIT_VERSION` of `tests/dump_helpers.py`. 2. In the second file (lines 34 to 40), compare
  the lock's version with `TOOLKIT_VERSION` and the chain's file names with the names the
  versions 1 to `TOOLKIT_VERSION` give. 3. In the third file (lines 100 and 115), compare the
  toolkit chain's versions with the versions 1 to `TOOLKIT_VERSION`.
  Reuses: `tests/dump_helpers.py`.
  Keep: what each test proves: a restore across versions, and that the lock and the chain agree
  with the toolkit's version. Lane: `unit`. Done when: both files are green at version 3.

- [ ] 3.2 Let the dataset migration tests follow the toolkit's version · D-7 · small 0
  Files: `tests/unit/tenancy/test_migrate_dataset.py`
  Steps: 1. Replace the literal `"3"` of the toolkit's stamp at lines 384, 397, 414 and 458 by
  `TOOLKIT_VERSION`. 2. In the test at lines 428 to 436 (a dump already at the last version is
  left as it is), stamp the dump with `TOOLKIT_VERSION` in place of `"3"`: its premise is the
  last version, whichever it is.
  Reuses: `tests/dump_helpers.py`.
  Keep: what each test proves: the step from 2 to 3 restates members, and the stamp guard leaves
  a dataset at the last version untouched. Lane: `unit`. Done when: the file is green at
  version 3.

- [ ] 3.3 Add the optional slot to the step model (lead) · D-6 · DEC-4 · small 8
  Files: `rdf_persistence/model/technical/migrations/rp_migrations_services.yaml`, `tests/unit/migrations/test_migration_files.py`
  Steps: 1. Write the tests: a step with `insert_into_sibling: /comments` loads; `comments`,
  `/Comments` and `/a/b` are refused, naming the
  step; `1__2.yaml` and `2__3.yaml` load as before. 2. Add the slot `insert_into_sibling`
  (string, `pattern: "^/[a-z][a-z0-9-]*$"`, `slot_uri: rp:insertIntoSibling`) to `MigrationStep`.
  3. The lead runs `make generate`.
  Reuses: the slots of `MigrationStep`, as the form.
  Keep: every other slot. Done when: the test file is green. This file is an input of a
  manifest: every pytest session in the worktree stops until `make generate` has run.

- [ ] 3.4 Build the request of a step that names a sibling · D-6 · DEC-4 · small 28
  Files: `rdf_persistence/migrations/services/step_operations.py`, `tests/unit/migrations/test_step_sibling.py` (new), `tests/unit/migrations/golden/step_requests.json` (new)
  Steps: 1. Before the edit, write the request texts of `1__2.yaml` and `2__3.yaml` to the one
  golden file and a test that compares. 2. Write the tests on an in-memory dataset: a step with
  the slot moves a matched statement from an unregistered graph to its sibling; matches nothing
  in a registered or loaded graph, in a registry graph, in the stamps graph or in a graph that
  ends with the suffix; runs through `migrate_dataset`; a step with the slot and no
  `insert_pattern` is refused, naming the step. 3. Add the three differences of D-6, and the
  refusal to `step_problem`.
  Reuses: `_STEP`, `_CLAUSE`, `checked_group`, `step_problem`.
  Keep: the request of a step without the slot, byte for byte; the rotation and the stamp move.
  Done when: both tests are green.

- [ ] 3.5 Add the migration to version 4 (lead) · D-7 · DEC-6 · small 40
  Files: `rdf_persistence/model/migrations/3__4.yaml` (new), `rdf_persistence/model/rp.yaml`, `tests/unit/migrations/test_toolkit_chain.py`
  Steps: 1. Change the chain test: the versions are 1 to 4 and the last migration moves 3 to 4
  with the steps of D-7, each of which `checked_group` accepts; first bring the table of D-7 to
  D-33 to D-35 (a part whose entity is a comment; a comment command's own types and slots), adding
  a step where one pattern cannot say it. 2. Write `3__4.yaml` with the nine
  steps of D-7 in their order, full IRIs, `insert_into_sibling: /comments`, the same pattern to
  delete and insert. 3. Set `version: "4"` in `rp.yaml`. 4. The lead runs `make generate`, which
  writes the lock.
  Reuses: `2__3.yaml`, as the form.
  Keep: `1__2.yaml` and `2__3.yaml`. Done when: the chain test and the files of tasks 3.1
  and 3.2 are green.

- [ ] 3.6 Prove the migration on stored records · D-7 · DEC-6
  Files: `tests/unit/migrations/test_comment_activity_migration.py` (new), `tests/integration/store/test_migration_requests.py`
  Steps: 1. In the unit file, build in code the fixture at version 3, which the integration
  file imports: worked examples 1 to 5 kept whole in the provenance graph; a comment command
  served with a book's replacement, with `rp:replies_to`; a comment-only record with a nested
  value; a removed comment (an invalidation whose class is `oa:Annotation` and whose graph is
  gone); a comment of an application class that extends the comment class; a record relayed and
  one pending; a part with no class; a registered aggregate holding a copy of a comment part's
  statements. 2. Assert after the migration: INV-6; no comment statement of D-2 in the
  provenance graph; the registered aggregate is unchanged; the part with no class stays; the
  activities decoded through `Outbox` equal those decoded before (INV-3); each record of
  examples 1 to 5 is divided as `placed` divides it; a second run changes nothing; the same
  through `migrate_dataset` and through a restore of a dump at 3. 3. In the integration file:
  the same fixture and assertions on `fuseki` and `oxigraph`; its line 369 compares the stamp
  with `TOOLKIT_VERSION`. 4. Paths of the invariants: each record has one relay mark, in its
  home graph (INV-5, the migration); the migrated tenant, dumped, restored and moved to another
  tenant, holds the same division and decodes to the same activities (INV-2 and INV-3, import
  and move).
  Reuses: `tests/unit/migrations/migration_steps.py`; the dump helpers of `tests/dump_helpers.py`.
  Keep: what the existing cases of the integration file prove. Done when: the unit file is green and the
  lead's `make test-containers` is green.

- [ ] 3.7 Ship the way back · D-8 · DEC-6
  Files: `docs/modules/ROOT/examples/merge-comment-activities.ru` (new), `docs/modules/ROOT/examples/stamp-toolkit-3.ru` (new), `tests/unit/migrations/test_comment_activity_way_back.py` (new)
  Steps: 1. Write the test: a system, an application and a tenant dataset stamped 3, the tenant
  holding the fixture of task 3.6; migrate all three; run the merge on the tenant and the stamp
  update on all three; each dataset equals its state before but for rotated version tokens, and
  each stamp is 3; a second run changes nothing. 2. Write the two updates: copy and `DROP SILENT
  GRAPH`; the stamp to 3; the graph IRIs as marked placeholders the operator fills.
  Reuses: `docs/modules/ROOT/examples/retype-abstract-part.rq`, as the form of a shipped query.
  Keep: no production code. Done when: the test is green.

- [ ] 3.8 Write the user's and the operator's text · D-8 · D-9 · DEC-1
  Files: `docs/modules/ROOT/pages/howto/gated-sparql.adoc`, `docs/modules/ROOT/pages/reference/upgrade-notes.adoc`, `docs/modules/ROOT/pages/reference/migration-files.adoc`
  Steps: 1. In the how-to, put the two texts of D-9 and move `:page-checked:`. 2. In the upgrade
  notes, under *Unreleased*: the rule in one sentence; the five breaking points of `proposal.md`,
  *What Changes*; the upgrade and the two ways back of D-8, with the includes of the two updates; the
  count query of RISK-4; plan the migration's time (RISK-7). 3. In the migration file reference:
  the slot, its pattern, what a step with it reads and writes.
  Reuses: the entries of *Unreleased*, as the form.
  Keep: every sentence says the rule as it is for a user; no sentence says what an earlier
  version did. Done when: `make check-docs` is green.

- [ ] 3.9 Say where a record is kept in the architecture pages · D-2 · D-4
  Files: `docs/modules/ROOT/pages/architecture/data-flows.adoc`, `docs/modules/ROOT/pages/howto/event-driven.adoc`
  Steps: 1. Where each page says that a commit writes its record to the provenance graph, add
  the placement rule in two sentences and a link to the how-to's section. 2. Move
  `:page-checked:`.
  Reuses: the pages' present wording.
  Keep: no consumer term. Done when: `make check-docs` is green.

- [ ] 3.10 Map the four scenarios of stage 1 that no test names · D-1 · D-23 · small 0
  Files: `tests/unit/iris/test_iris_policy.py`, the test file of the start-up check of
  `ServiceKit`, one test file of `tests/unit/tenancy/`
  Steps: 1. Mark the tests at lines 142 to 178 of the first file with the scenarios of
  `rp-iri-policy` they prove: "a name that meets another graph", "a provenance template ending in
  the suffix", "what the name is checked against". 2. Add the missing case: a service with such a
  policy refuses to start. 3. Add one small test for "a tenant is deleted" of `rp-tenancy`, and
  name it in the table of design.md D-1 in place of "none". 4. Run `make scenario-map`.
  Reuses: the fixtures and the `spec` markers of the files.
  Keep: every assertion. Done when: `make check-map CHANGE=comment-activity-graph` is green.

- [ ] 3.11 Say in the policy page what start-up refuses · D-1 · D-24 · D-25 · small 1
  Files: `docs/modules/ROOT/pages/howto/iri-policy.adoc`, `docs/modules/ROOT/pages/reference/upgrade-notes.adoc`,
  the docstring of `Iris.require_roots_apart`, the generated Python API page
  Steps: 1. In the how-to, lines 73 to 75: the comment activity graph, the `/comments` ending,
  the refusal of a root whose IRIs can meet the graph. 2. In the upgrade notes: the two policies
  of D-24 and D-25 that are refused at start though nothing meets. 3. Name the comment activity
  graph in the first line of the docstring and regenerate the page.
  Reuses: the present list of refusals, as the form.
  Keep: the wording rule of task 3.8. Done when: `make check-docs` is green.

- [ ] 3.12 Correct the table of places in design.md D-1 (lead) · D-1 · D-23 · small 0
  Files: `openspec/changes/comment-activity-graph/design.md`
  Steps: 1. The row on key queries: say what holds for file keys (`key_reads.py:17`,
  `tenant_sweep.py:40`). 2. Add a row for `ApplicationDatabase.refuse_objects`.
  Keep: every other row. Done when: each row agrees with the code.

## Verification

Per stage, by the lead: `make reindex-graph` and `impact` at the start; `make check-all` once
before the pull request and once after the fix pass; `make test-containers` in stages 2 and 3;
`make check-docs` in stage 3; the review set. For the change: `openspec validate
comment-activity-graph --strict`; the clarity gate (`evidence/clarity-gate.md`); the golden files
of task 2.1 unchanged from stage 2's base to the end; the owner's acceptance demo of `proposal.md`.
At the archive, the steward sets the Purpose of `rp-sparql-surface` to the text of D-9.
