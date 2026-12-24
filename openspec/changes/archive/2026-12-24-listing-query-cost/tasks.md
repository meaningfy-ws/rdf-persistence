> Derives from: EPIC `listing-query-cost` (proposal.md), DEC-1 to DEC-6; issues #963, #252, #971. Decisions D-1 to D-7, invariants INV-1 to INV-5, risks and open questions: design.md.

Appetite LARGE: four stages (re-shaped 2026-12-22, `evidence/decisions-log.md`), each its own
branch `feat/listing-query-cost-<n>` from `develop` and its own PR; review set and checker per
`epic-delivery` for LARGE. Starts after: none.

Every builder task: the failing test first, in the tier named, seen red for the reason the test
names; narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task
gate `make lint check-quality`, once, in the background (P-0049). Builders never commit. Guards,
word for word from `AGENTS.md`: never run by hand `make test-fast`, `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a
process by PID only, never `pkill -f` or any kill by pattern. A task that edits a file listed
under `inputs` of an `rp-manifest.json` (the generator package and the library modules in
`rdf_persistence_generation/library_interface.py` `READING`) stops every pytest session until
`make generate` runs: its brief says so, and its builder works in its own worktree and runs
`make generate` there. Here that is tasks 1.2 and 4.2. Commit body `Refs: listing-query-cost <task> <D-n>`.

**A profile run** is `uv run pytest tests/perf/store/<file> -m perf -s -p no:randomly`, three
times, by the lead, never by a builder; each figure is written to `evidence/figures.md` with its
range, the load average and the commit.

**Tests moved or rewritten:** the three query-text tests of
`tests/unit/persistence/test_listing_query.py:890, 901, 908` stay: the member-list form stays
(D-1). Tasks 4.4 and 4.4c rewrite the kept cases of task 1.5 in `test_member_source.py` (a
shelf with a rule; an empty shelf and a hidden `has_part`) and task 4.5 its `deep` case: each then expects a
`MemberJoin`. Task 4.6 rewrites the case of task 1.6 that allows the member-list form.

**Scenario map.** Builders list their new test ids with the scenario each marks
(`@pytest.mark.spec`); the lead adds the rows to `tests/audit/scenario-map.csv` at each close.

GitNexus `impact`, read 2026-12-22 on an index 505 commits behind, so stale: `_membership_parts`
LOW, 2 direct callers; `CommitRefusals._still_referenced` LOW, 1 direct caller; `held_plan` and
`_keyset_query` not found. Tasks 1.1, 2.1, 3.1 and 4.1 re-run it on a fresh index.

## 1. Stage 1: the membership filter in the query (#963)

- [x] 1.1 **Re-ground and baseline (lead).** `make reindex-graph` once the slot is granted, then
  `impact` on `held_plan`, `_membership_parts`, `ReferenceCollections.members`,
  `GuardedCatalogue._hiding`; HIGH or CRITICAL goes to the owner. Re-read design.md's Context
  rows for the held listing on the branch. Profile run of `test_profile_listing.py`, and one held page at
  10,000 under `cProfile` with the shares of: the collection read and decode, `policy.may`, the
  query text, the store. · D-1 · DEC-6
  - Done when: each anchor holds or its drift is back with the planner; the before figures and
    the shares are in `evidence/figures.md`.

- [x] 1.2 **`MemberSource` on the plan** (builder, own worktree, the generate guard). · D-1 · small 10
  - Test first (unit) `tests/unit/persistence/test_listing.py`: a `ListPlan` takes `held_join`
    and `excluded_join`, each a `MemberJoin` whose `join_sources` are `MemberSource`s of two IRIs,
    and both default to none.
  - Files: `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`. Written by
    `make generate` only (read, not run: under `**/generated/**`, the toolkit and the toy
    project): `rdf_persistence/persistence/services/generated/` (the Python models and
    `openapi-components.json`) and `tests/fixtures/library/web/src/domain/generated/rp_service.ts`.
    Goldens refreshed by command, never by hand, and counted with the generated files:
    `tests/fixtures/model-shape.yaml` (`make refresh-snapshot`) and
    `tests/fixtures/library/golden/served_typescript/rp_service.ts`
    (`make refresh-served-golden`).
  - Keep: `held_iris`, `excluded_iris` and every other slot of `ListPlan`; the served OpenAPI
    golden `tests/fixtures/library/golden/openapi/openapi.json` unchanged.
  - Done when: the test green; `make generate`, `make refresh-snapshot` and
    `make refresh-served-golden` run in the worktree, and their diff holds only the new classes
    and slots (in the YAML, the generated files, `model-shape.yaml` and the two `rp_service.ts`);
    the OpenAPI golden has no diff.

- [x] 1.3 **The join in the query** (builder; after 1.2). · D-1 · INV-1 · small 40
  - Test first (unit) `tests/unit/persistence/test_listing_query.py`: a plan whose `held_join`
    has one source renders a one-row `VALUES (?held_source ?held_source_graph)` table, one
    `GRAPH ?held_source_graph { ?held_source <has_part> ?root }` and the own-graph filter of D-1,
    and no `VALUES ?root`; with `excluded_join`, one `FILTER NOT EXISTS` of the same, its
    variables `?excluded_…`; with both, no variable is shared; the text holds no member IRI. `tests/unit/persistence/test_listing.py`: on the fake
    store, a page, its total and a second page by cursor are right for both; a member with two
    typed graphs whose own graph is hidden is not held and not left out.
  - Files: `rdf_persistence/persistence/services/listing_query.py`.
  - Keep: the rendering of `held_iris` and `excluded_iris`; `cursor.py`; `scope_guard.py`.
  - Done when: the tests green; `make check-architecture`.

- [x] 1.4 **A graph read without one slot's values** (builder; parallel with 1.3). · D-3 · small 40
  - Test first (unit) `tests/unit/persistence/test_session.py` (or the file that tests
    `get_graph`): `head_graph(iri, sample=p)` of an aggregate with 1,000 values of `p` returns
    every other statement and exactly one of `p`; with one literal among them, that literal; with
    none, none; through a guard, a protected slot is left out as in `get_graph`; no graph raises
    `NotFound`.
  - Files: `rdf_persistence/persistence/services/aggregate_reads.py`, `session.py`.
  - Keep: `get_graph` and `stored_graph`.
  - Done when: the tests green.

- [x] 1.5 **`member_source`** (builder; after 1.2 and 1.4). · D-2 · D-3 · INV-2 · small 50
  - Test first (unit) `tests/unit/collaboration/test_member_source.py` (new): a plain shelf gives
    a `MemberJoin` of one `MemberSource` with its graph; `deep=True`, a shelf with a rule, an
    empty shelf, a shelf whose `has_part` the caller may not read and a shelf with one plain
    literal among its IRIs each give the `MemberList` of `members`; a shelf with one
    language-tagged literal among 1,000 IRIs raises the `StoredDataInvalid` of `members`; a
    non-collection, an unknown collection and a forbidden collection raise what `members` raises.
  - Files: `rdf_persistence/collaboration/services/collection_reads.py`,
    `reference_collections.py`.
  - Keep: `members` and `MemberList`.
  - Done when: the tests green.

- [x] 1.6 **`held_plan` uses the source** (builder; after 1.3 and 1.5). · D-1 · D-2 · small 20
  - Test first (unit) `tests/unit/api/test_listing_membership.py`: every existing case stays; new:
    for a plain shelf the store is asked no query that holds a member IRI; a plan never holds
    both forms of one filter.
  - Files: `rdf_persistence/api/entrypoints/listing_membership.py`,
    `rdf_persistence/collaboration/services/collaboration.py` (`member_source` delegates to
    `ReferenceCollections`, as `members` does).
  - Done when: the file green.

- [x] 1.7 **Equivalence** (tester; after 1.6). · D-4 · INV-1 · INV-2
  - `tests/unit/api/test_listing_membership_equivalence.py` (new): the two properties of INV-1
    and INV-2 with the steps the Invariants table names, except those marked "stage 4", and
    every case D-4 lists for stage 1.
  - Done when: the property green; a failing case is reported as OQ-2, not changed, and stage 1
    waits for the owner.

- [x] 1.8 **The joined page on the real store** (tester; after 1.6, parallel with 1.7; one
  behaviour, checked for its answer and for its time). · D-1 · INV-2 · DEC-5
  - `tests/integration/store/test_listing_queries_fuseki.py`: the joined held and excluded page on
    Fuseki, with a hidden member and a member of two typed graphs whose own graph is hidden;
    `head_graph` on Fuseki samples the literal when a shelf holds one literal among IRIs (D-3).
  - `tests/perf/store/test_profile_listing.py`: the held and excluded pages assert
    `PAGE_MEDIAN_MS` at 1,000 and 10,000; 100,000 is reported, never asserted; two new runs at
    10,000 with no budget yet, one `deep` (a nesting shelf whose 10,000 books sit in 10
    sub-shelves), one on a shelf of 10,000 books by its rule. They are the before figures of
    stage 4, and task 4.8 gives them the budget.
  - Done when: the Fuseki test green; the perf file collects.

- [x] 1.9 **Figures and close (lead).** Profile run of `test_profile_listing.py`; before and
  after in `evidence/figures.md`; `CHANGELOG.md` under `[Unreleased]`; `docs` pages
  `reference/http-api.adoc` and `howto/reference-collections.adoc` re-read, changed only where
  they say how members are resolved; `make check-all`, `make test-containers`. · DEC-5 · DEC-6
  - Done when: both pages are at or under 300 ms at 10,000 in three runs and not superlinear from
    1,000, or the error matrix row "over 300 ms after stage 1" is followed. (excluded page: D-11)

## 2. Stage 2: referrers and the refused cascade (#252)

- [x] 2.1 **Re-ground and baseline (lead).** `impact` on `ReferrerReads.referrers`,
  `ReachApi.referrers`, `CommitRefusals._still_referenced`. Profile run of
  `test_profile_referrers.py`; one referrers page at 10,000 and one refused cascade at 499 under
  `cProfile`, with the shares of the store read, the judgement, naming and sorting, and the item
  building. · D-5 · D-6
  - Done when: the before figures and the shares are in `evidence/figures.md`, with one line
    saying whether item building is the largest share of the page (the condition of 2.3).

- [x] 2.2 **The diagnosis reads rows once** (builder). · D-6 · INV-4 · small 40
  - Test first (unit) `tests/unit/persistence/test_session_referenced_removal.py`: the cases at
    :145, :158 and :379 stay; new: with three refused roots the store is asked exactly two reads
    by the diagnosis, and `InUse` equals the one built before the change; a removed root the
    caller cannot read is not asked about; the five cases INV-4 names.
  - Files: `rdf_persistence/persistence/services/commit_refusals.py`, `referrers.py`.
  - Done when: the file green; `tests/unit/collaboration/test_referenced_removals.py` and
    `tests/unit/api/test_delete_in_use.py` green.

- [x] 2.3 **The referrers page builds its own items** (builder; parallel with 2.2; only if 2.1
  shows item building as the largest share of the page, else OQ-3 goes to the owner and the
  page part of 2.4 and 2.5 is dropped, with the requirement "A referrers page builds only its
  own items" taken out of `specs/rp-service-api/spec.md` by the lead). · D-5 · INV-3 · small 40
  - Test first (unit) `tests/unit/collaboration/test_collaboration_referrers.py`: `referrer_page`
    equals the slice of `referrers`, with the same `hidden_count`, and the total; `locate` is
    called once per item of the page.
  - Files: `rdf_persistence/collaboration/services/referrer_reads.py`, `collaboration.py`.
  - Keep: `Collaboration.referrers`.
  - Done when: the file green.

- [x] 2.3b **The route asks for its page** (builder; after 2.3, same condition). · D-5 · small 10
  - Test first (unit) `tests/unit/api/test_referrers_route.py`: every case stays; new: the route
    calls `referrer_page` with its offset and limit and slices nothing itself.
  - Files: `rdf_persistence/api/entrypoints/reach_api.py`.
  - Done when: the file green.

- [x] 2.4 **Page property and Fuseki** (tester; after 2.2 and 2.3b). · D-5 · D-6 · INV-2 · INV-3 · INV-4
  - The property of INV-3 in `tests/unit/api/test_referrers_route.py`, with the steps the
    Invariants table names;
    `tests/integration/store/test_referenced_removal.py`: a refused removal of three roots on
    Fuseki carries the same `InUse`.
  - Done when: both green.

- [x] 2.5 **Figures, budgets and close (lead).** Profile run of `test_profile_referrers.py`.
  The referrers page asserts `PAGE_MEDIAN_MS` at 10,000. `CASCADE_MEDIAN_MS` is set to the after
  median at 499 times 1.2 and asserted. `evidence/figures.md`, `CHANGELOG.md`, `make check-all`,
  `make test-containers`. · DEC-5
  - Done when: the cascade's after range lies below its before range and the page is at or under
    300 ms, or the matching error matrix row is followed. (referrers page: OQ-3, D-14)

## 3. Stage 3: the stream (#971)

- [x] 3.1 **Re-ground, baseline and the parts (lead).** `impact` on `_keyset_query` and
  `SparqlCatalogue._summaries`. Profile run of the stream test and the page test of
  `test_catalogue_budgets.py`. Then one summary request of the 1,226 fixture sent to Fuseki in
  parts, three times each: the count, the `BEFORE` part, the page sub-select, the whole
  request. · D-7
  - Done when: the before figures and the four medians are in `evidence/figures.md`, with one
    line naming the largest share. The lead then stops and brings the medians to the owner,
    who chooses 3.2 or 3.3 (D-7).

- [x] ~~3.2~~ **Struck** (D-15, `evidence/decisions-log.md`: the summary join is not the largest
  share, so D-7's condition is not met). **Two reads per page** (builder; only if the owner chooses it from 3.1's
  timing). · D-7 · INV-5 · small 40
  - Test first (unit) `tests/unit/persistence/test_catalogue.py`: a summary page asks the store
    exactly two queries; `test_a_walk_skips_a_root_deleted_between_its_reads` (the root is left
    out and `next_after` is kept); `test_a_walk_reaches_imported_roots_once`; :236-253,
    :282-305 and :349 stay green.
  - Files: `rdf_persistence/persistence/services/catalogue_queries.py`, `sparql_catalogue.py`.
  - Done when: the file green.

- [x] 3.2b **The walk on Fuseki** (tester; after 3.2, or after 3.1 when 3.2 is not taken). · D-7 · INV-5
  - `tests/integration/store/test_catalogue.py`: `test_a_two_graph_root_is_reached_once`, a
    summary walk on Fuseki over a root with two typed aggregate graphs.
  - Done when: the test green.

- [x] ~~3.3~~ **Struck** (D-15, `evidence/decisions-log.md`: no stream median is over 1,045 ms, so
  no re-baseline). **Re-baseline** (lead; only if the owner chooses it, or the median of three runs after it
  is over 1,045 ms). `STREAM_MEDIAN_MS` becomes the median of three idle runs times 1.2; one
  line in `evidence/decisions-log.md` with the figures and the reason; a comment on #971, shown
  to the owner before it is posted. · DEC-4
  - Done when: the line is written and the test green on an idle machine.

- [x] 3.4 **Figures and close (lead; after stages 1 and 2 are merged).** Profile runs of all
  three files on an idle machine, one at a time (DEC-6); the table of the Demo in
  `evidence/figures.md`; `CHANGELOG.md`; `make check-all`, `make test-containers`; the
  acceptance report. · DEC-5 · DEC-6
  - Done when: every target of the EPIC's success measure reads met, or names its recorded
    exception (DEC-4, OQ-3).

## 4. Stage 4: rules and `deep` in the query (#963, DEC-2 in full)

Starts after stage 1 is merged: it builds on `MemberJoin`, `head_graph` and `member_source`.

- [x] 4.1 **Re-ground and baseline (lead).** `make reindex-graph` once the slot is granted, then
  `impact` on `CollectionReads.gather`, `descend`, `direct`, `ReferenceCollections.member_source`,
  `_membership_parts`; HIGH or CRITICAL goes to the owner. Re-read design.md's Context row and
  facts on rules and the walk on the branch, and count the requests of one `deep` read per
  collection entered against D-2's counts. Profile run of
  `test_profile_listing.py`: the `deep` and ruled runs of task 1.8 are the before figures. · D-2 · DEC-6
  - Done when: each anchor holds or its drift is back with the planner; the request counts and the
    before figures are in `evidence/figures.md`.

- [x] 4.2 **The rule and the structure on the plan** (builder, own worktree, the generate guard). · D-2 · small 15
  - Test first (unit) `tests/unit/persistence/test_listing.py`: a `MemberSource` takes
    `source_names`, `rule_targets` and `rule_conditions` (of `Condition`), and a `MemberJoin`
    takes `join_structure`; all default to none.
  - Files: `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`; the
    generated files and the two goldens as task 1.2 lists them, by the same commands.
  - Done when: the test green; `make generate`, `make refresh-snapshot` and
    `make refresh-served-golden` run in the worktree, and their diff holds only the new slots; the
    OpenAPI golden has no diff.

- [x] 4.3 **The rule branch in the query** (builder; after 4.2). · D-2 · INV-1 · small 30
  - Test first (unit) `tests/unit/persistence/test_listing_query.py`: a source with a rule
    renders D-2's rule branch, its conditions as `condition_patterns` renders them; a held and an
    excluded join that both carry a rule share no variable with each other or with `MATCHING`
    (every join variable starts `held_` or `excluded_`); one plain source renders D-1's text
    unchanged; the text holds no member IRI. `tests/unit/persistence/test_listing.py`: on the
    fake store, a ruled source lists its matches once each with the right total and cursor; a
    rule met only in a hidden second graph holds nothing.
  - Files: `rdf_persistence/persistence/services/listing_query.py`.
  - Keep: D-1's rendering; the rendering of `held_iris` and `excluded_iris`.
  - Done when: the tests green; `make check-architecture`.

- [x] 4.3b **Several sources in one join** (builder; after 4.3). · D-2 · INV-1 · small 25
  - Test first (unit) `tests/unit/persistence/test_listing_query.py`: two sources render one
    `VALUES (?held_source ?held_source_graph)` table, joined by `UNION` with the rule branches;
    `source_names` false leaves the source out of the table; a held join with no branch keeps
    none and an excluded one leaves nothing out. `tests/unit/persistence/test_listing.py`: on the
    fake store, a rule and `has_part` naming the same member list it once.
  - Files: `rdf_persistence/persistence/services/listing_query.py`.
  - Done when: the tests green.

- [x] 4.3c **The structure is never held** (builder; after 4.3b). · D-2 · INV-1 · small 15
  - Test first (unit) `tests/unit/persistence/test_listing_query.py`: `join_structure` renders
    one `NOT IN` after the held join's branches, and in an excluded join inside its
    `FILTER NOT EXISTS`. `tests/unit/persistence/test_listing.py`: on the fake store, a listing
    of the collection class with a structure IRI neither holds it under `held_by` nor leaves it
    out under `not_held_by`.
  - Files: `rdf_persistence/persistence/services/listing_query.py`.
  - Done when: the tests green.

- [x] 4.4 **The rule into the source** (builder; after 4.2, parallel with 4.3). · D-2 · INV-2 · small 25
  - Test first (unit) `tests/unit/collaboration/test_member_source.py`: a shelf with a rule gives
    one source with the `targets` and `conditions` of `rule_plan`; with `has_part` too, both; a
    hidden rule gives no rule.
  - Files: `rdf_persistence/collaboration/services/collection_reads.py`,
    `reference_collections.py`.
  - Keep: `members`, `gather`, `direct`.
  - Done when: the file green.

- [x] 4.4b **The rule's checks, in `find`'s order** (builder; after 4.4). · D-2 · INV-2 · small 20
  - Test first (unit) `tests/unit/collaboration/test_member_source.py`: a rule on a protected
    slot, a rule with a path and a member class that is not served each raise the
    `StoredDataInvalid` `members` raises; a caller who may read the shelf but not list the
    tenant gets the `Forbidden` `members` gives, at the same point; a refused slot in
    `rule_targets` gives the same refusal as `find`.
  - Files: `rdf_persistence/collaboration/services/collection_reads.py`,
    `reference_collections.py`.
  - Done when: the file green.

- [x] 4.4c **The `has_part` source** (builder; after 4.4). · D-2 · INV-2 · small 10
  - Test first (unit) `tests/unit/collaboration/test_member_source.py`: a hidden `has_part`
    gives `source_names` false; an empty shelf gives a source.
  - Files: `rdf_persistence/collaboration/services/collection_reads.py`,
    `reference_collections.py`.
  - Done when: the file green.

- [x] 4.5 **The `deep` walk of the collections** (builder; after 4.3c, 4.4b and 4.4c). · D-2 · INV-1 · INV-2 · small 60
  - Test first (unit) `tests/unit/collaboration/test_member_source.py`: `deep` on a nesting
    shelf gives one source per collection entered and the structure `gather` subtracts; a
    sub-shelf the caller may not read is not entered; a sub-shelf with its own rule gives its
    rule; a cycle ends; a collection of collections keeps the collections it enters as members;
    a sub-shelf of another member class raises `StoredDataInvalid`; each level is walked with a
    `ListPlan` in a `trusted` block, over the classes D-2 names for that case, and
    `sub_collections` no longer calls `heads`; a refused sub-collection raises at the point
    `members` raises it; no collection is read with `get_graph`, and no query the store is
    asked holds a book IRI.
  - Files: `rdf_persistence/collaboration/services/collection_reads.py`,
    `reference_collections.py`.
  - Keep: `members` and `gather`; the judgement of `descend`, `nested` and `sub_collections`.
  - Done when: the file green.

- [x] 4.6 **`held_plan` sets the join only** (builder; after 4.5). · D-2 · small 10
  - Test first (unit) `tests/unit/api/test_listing_membership.py`: every existing case stays;
    the member-list form stays only for a plain literal in `has_part` (OQ-5); new: for a ruled
    shelf and for `deep` the store is asked no query that holds a member IRI; outside the OQ-5
    case a plan never holds `held_iris` or `excluded_iris`.
  - Files: `rdf_persistence/api/entrypoints/listing_membership.py`.
  - Done when: the file green.

- [x] 4.6b **The `deep` listing at the API** (tester; after 4.6). · D-2 · spec
  - `tests/unit/api/test_listing_membership.py`: the spec's scenarios "a deep listing names only
    the collections it enters" and "a deep listing of collections" end to end: the pages, the
    `total` and the cursor of the next page, for `held_by` and `not_held_by`.
  - Done when: the file green.

- [x] 4.7 **Equivalence for rules and `deep`** (tester; after 4.6). · D-4 · INV-1 · INV-2
  - `tests/unit/api/test_listing_membership_equivalence.py`: the steps marked (stage 4) in the
    Invariants table, and every case D-4 adds for stage 4, "both filters, a rule on both"
    among them.
  - Done when: the properties green; a failing case is reported as OQ-2, not changed, and stage 4
    waits for the owner.

- [x] 4.8 **The ruled and `deep` pages on the real store** (tester; after 4.6, parallel with 4.7;
  one behaviour, checked for its answer and for its time). · D-2 · INV-2 · DEC-5
  - `tests/integration/store/test_listing_queries_fuseki.py`: a ruled held and excluded page, and
    a `deep` page with a cycle, a sub-shelf the caller may not read and a member of two typed
    graphs whose own graph is hidden.
  - `tests/perf/store/test_profile_listing.py`: the `deep` and ruled runs of task 1.8 assert
    `PAGE_MEDIAN_MS` at 1,000 and 10,000, like the plain page; 100,000 is reported, never
    asserted. A run on one collection of 1,000 sub-shelves of 10 books each reports its time,
    request count and query length to `evidence/figures.md` (RISK-7); it asserts nothing.
  - Done when: the Fuseki test green; the perf file collects.

- [x] 4.9 **Figures and close (lead).** Profile run of `test_profile_listing.py`; before and
  after in `evidence/figures.md`; `CHANGELOG.md`; `howto/reference-collections.adoc` and
  `reference/http-api.adoc` re-read, changed only where they say how members are resolved;
  `make check-all`, `make test-containers`. · DEC-5 · DEC-6
  - Done when: the ruled and `deep` pages are at or under 300 ms at 10,000 in three runs and not
    superlinear from 1,000, or the error matrix row "A ruled or `deep` page is over 300 ms" is
    followed.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 and 1.4 · [x] 1.5 · [x] 1.6 · [x] 1.7 and 1.8 · [x] 1.9
- [x] 2.1 · [x] 2.2 and 2.3 (conditional) · [x] 2.3b (conditional) · [x] 2.4 · [x] 2.5
- [x] 3.1 · [x] ~~3.2~~ (struck) · [x] 3.2b · [x] ~~3.3~~ (struck) · [x] 3.4
- [x] 4.1 · [x] 4.2 · [x] 4.3 and 4.4 · [x] 4.3b and 4.4b · [x] 4.3c and 4.4c · [x] 4.5 · [x] 4.6 · [x] 4.6b, 4.7 and 4.8 · [x] 4.9

A task's file limit of 3 counts every file it edits, tests included, generated files aside.

Stages 1, 2 and 3 may be built in parallel. They share `collaboration/services/collaboration.py`
(tasks 1.6 and 2.3, different methods) and the close files (`CHANGELOG.md`,
`evidence/figures.md`, `tests/audit/scenario-map.csv`): the second to land rebases on `develop`
before its PR. Stage 4 starts after stage 1 is merged and may run beside stages 2 and 3; it
shares only the close files with them. Profile runs are the lead's and run one at a time, never
while another stage's Fuseki lane runs. Stage 3 closes last of stages 1 to 3: task 3.4 measures
all three files. If stage 4 is merged before task 3.4, that run holds its rows; otherwise task
4.9 adds the ruled and `deep` rows to the Demo table from its own idle runs (DEC-6).

## Verification

`openspec validate listing-query-cost --strict`; per stage `make check-all` and
`make test-containers`; the three profile runs against the targets of the EPIC's success measure;
the clarity gate in `evidence/clarity-gate.md`.
