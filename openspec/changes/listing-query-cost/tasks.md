> Derives from: EPIC `listing-query-cost` (proposal.md), DEC-1 to DEC-6; issues #963, #252, #971. Decisions D-1 to D-7, invariants INV-1 to INV-5, risks and open questions: design.md.

Appetite MEDIUM: three stages, each its own branch `feat/listing-query-cost-<n>` from `develop`
and its own PR; review set and checker per `epic-delivery` for MEDIUM. Starts after: none.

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
`make generate` there. Here that is task 1.2. Commit body `Refs: listing-query-cost <task> <D-n>`.

**A profile run** is `uv run pytest tests/perf/store/<file> -m perf -s -p no:randomly`, three
times, by the lead, never by a builder; each figure is written to `evidence/figures.md` with its
range, the load average and the commit.

**Tests moved or rewritten:** none. The three query-text tests of
`tests/unit/persistence/test_listing_query.py:890, 901, 908` stay: the member-list form stays
(D-1).

**Scenario map.** Builders list their new test ids with the scenario each marks
(`@pytest.mark.spec`); the lead adds the rows to `tests/audit/scenario-map.csv` at each close.

GitNexus `impact`, read 2026-12-22 on an index 505 commits behind, so stale: `_membership_parts`
LOW, 2 direct callers; `CommitRefusals._still_referenced` LOW, 1 direct caller; `held_plan` and
`_keyset_query` not found. Tasks 1.1, 2.1 and 3.1 re-run it on a fresh index.

## 1. Stage 1: the membership filter in the query (#963)

- [ ] 1.1 **Re-ground and baseline (lead).** `make reindex-graph` once the slot is granted, then
  `impact` on `held_plan`, `_membership_parts`, `ReferenceCollections.members`,
  `GuardedCatalogue._hiding`; HIGH or CRITICAL goes to the owner. Re-read design.md's Context
  rows for the held listing on the branch. Profile run of `test_profile_listing.py`, and one held page at
  10,000 under `cProfile` with the shares of: the collection read and decode, `policy.may`, the
  query text, the store. · D-1 · DEC-6
  - Done when: each anchor holds or its drift is back with the planner; the before figures and
    the shares are in `evidence/figures.md`.

- [ ] 1.2 **`MemberSource` on the plan** (builder, own worktree, the generate guard). · D-1 · small 10
  - Test first (unit) `tests/unit/persistence/test_listing.py`: a `ListPlan` takes `held_source`
    and `excluded_source`, each a `MemberSource` of two IRIs, and both default to none.
  - Files: `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`; generated
    files by `make generate` only.
  - Keep: `held_iris`, `excluded_iris` and every other slot of `ListPlan`.
  - Done when: the test green; `make generate` run in the worktree and its diff holds only the
    new class and slots.

- [ ] 1.3 **The join in the query** (builder; after 1.2). · D-1 · INV-1 · small 40
  - Test first (unit) `tests/unit/persistence/test_listing_query.py`: a plan with `held_source`
    renders one `GRAPH <graph> { <collection> <has_part> ?root }` with the own-graph filter of
    D-1 and no `VALUES ?root`; with `excluded_source`, one `FILTER NOT EXISTS` of the same two
    lines; the text holds no member IRI. `tests/unit/persistence/test_listing.py`: on the fake
    store, a page, its total and a second page by cursor are right for both; a member with two
    typed graphs whose own graph is hidden is not held and not left out.
  - Files: `rdf_persistence/persistence/services/listing_query.py`.
  - Keep: the rendering of `held_iris` and `excluded_iris`; `cursor.py`; `scope_guard.py`.
  - Done when: the tests green; `make check-architecture`.

- [ ] 1.4 **A graph read without one slot's values** (builder; parallel with 1.3). · D-3 · small 40
  - Test first (unit) `tests/unit/persistence/test_session.py` (or the file that tests
    `get_graph`): `head_graph(iri, sample=p)` of an aggregate with 1,000 values of `p` returns
    every other statement and exactly one of `p`; with none, none; through a guard, a protected
    slot is left out as in `get_graph`; no graph raises `NotFound`.
  - Files: `rdf_persistence/persistence/services/aggregate_reads.py`, `session.py`.
  - Keep: `get_graph` and `stored_graph`.
  - Done when: the tests green.

- [ ] 1.5 **`member_source`** (builder; after 1.2 and 1.4). · D-2 · D-3 · INV-2 · small 50
  - Test first (unit) `tests/unit/collaboration/test_member_source.py` (new): a plain shelf gives
    a `MemberSource` with its graph; `deep=True`, a shelf with a rule, an empty shelf and a shelf
    whose `has_part` the caller may not read each give the `MemberList` of `members`; a
    non-collection, an unknown collection and a forbidden collection raise what `members` raises.
  - Files: `rdf_persistence/collaboration/services/collection_reads.py`,
    `reference_collections.py`.
  - Keep: `members` and `MemberList`.
  - Done when: the tests green.

- [ ] 1.6 **`held_plan` uses the source** (builder; after 1.3 and 1.5). · D-1 · D-2 · small 20
  - Test first (unit) `tests/unit/api/test_listing_membership.py`: every existing case stays; new:
    for a plain shelf the store is asked no query that holds a member IRI; a plan never holds
    both forms of one filter.
  - Files: `rdf_persistence/api/entrypoints/listing_membership.py`,
    `rdf_persistence/collaboration/services/collaboration.py` (`member_source` delegates to
    `ReferenceCollections`, as `members` does).
  - Done when: the file green.

- [ ] 1.7 **Equivalence** (tester; after 1.6). · D-4 · INV-1 · INV-2
  - `tests/unit/api/test_listing_membership_equivalence.py` (new): the two properties of INV-1
    and INV-2 with the steps the Invariants table names, and every case D-4 lists.
  - Done when: the property green; a failing case is reported as OQ-2, not changed, and stage 1
    waits for the owner.

- [ ] 1.8 **The joined page on the real store** (tester; after 1.6, parallel with 1.7; one
  behaviour, checked for its answer and for its time). · D-1 · INV-2 · DEC-5
  - `tests/integration/store/test_listing_queries_fuseki.py`: the joined held and excluded page on
    Fuseki, with a hidden member and a member of two typed graphs whose own graph is hidden.
  - `tests/perf/store/test_profile_listing.py`: the held and excluded pages assert
    `PAGE_MEDIAN_MS` at 1,000 and 10,000; 100,000 is reported, never asserted; two new runs at
    10,000 with no budget, one `deep`, one on a shelf with a rule (the figures of OQ-1).
  - Done when: the Fuseki test green; the perf file collects.

- [ ] 1.9 **Figures and close (lead).** Profile run of `test_profile_listing.py`; before and
  after in `evidence/figures.md`; `CHANGELOG.md` under `[Unreleased]`; `docs` pages
  `reference/http-api.adoc` and `howto/reference-collections.adoc` re-read, changed only where
  they say how members are resolved; `make check-all`, `make test-containers`. · DEC-5 · DEC-6
  - Done when: both pages are at or under 300 ms at 10,000 in three runs and not superlinear from
    1,000, or the error matrix row "over 300 ms after stage 1" is followed.

## 2. Stage 2: referrers and the refused cascade (#252)

- [ ] 2.1 **Re-ground and baseline (lead).** `impact` on `ReferrerReads.referrers`,
  `ReachApi.referrers`, `CommitRefusals._still_referenced`. Profile run of
  `test_profile_referrers.py`; one referrers page at 10,000 and one refused cascade at 499 under
  `cProfile`, with the shares of the store read, the judgement, naming and sorting, and the item
  building. · D-5 · D-6
  - Done when: the before figures and the shares are in `evidence/figures.md`, with one line
    saying whether item building is the largest share of the page (the condition of 2.3).

- [ ] 2.2 **The diagnosis reads rows once** (builder). · D-6 · INV-4 · small 40
  - Test first (unit) `tests/unit/persistence/test_session_referenced_removal.py`: the cases at
    :145, :158 and :379 stay; new: with three refused roots the store is asked exactly two reads
    by the diagnosis, and `InUse` equals the one built before the change; a removed root the
    caller cannot read is not asked about; the five cases INV-4 names.
  - Files: `rdf_persistence/persistence/services/commit_refusals.py`, `referrers.py`.
  - Done when: the file green; `tests/unit/collaboration/test_referenced_removals.py` and
    `tests/unit/api/test_delete_in_use.py` green.

- [ ] 2.3 **The referrers page builds its own items** (builder; parallel with 2.2; only if 2.1
  shows item building as the largest share of the page, else OQ-3 goes to the owner and the
  page part of 2.4 and 2.5 is dropped, with the requirement "A referrers page builds only its
  own items" taken out of `specs/rp-service-api/spec.md` by the lead). · D-5 · INV-3 · small 40
  - Test first (unit) `tests/unit/collaboration/test_collaboration_referrers.py`: `referrer_page`
    equals the slice of `referrers`, with the same `hidden_count`, and the total; `locate` is
    called once per item of the page.
  - Files: `rdf_persistence/collaboration/services/referrer_reads.py`, `collaboration.py`.
  - Keep: `Collaboration.referrers`.
  - Done when: the file green.

- [ ] 2.3b **The route asks for its page** (builder; after 2.3, same condition). · D-5 · small 10
  - Test first (unit) `tests/unit/api/test_referrers_route.py`: every case stays; new: the route
    calls `referrer_page` with its offset and limit and slices nothing itself.
  - Files: `rdf_persistence/api/entrypoints/reach_api.py`.
  - Done when: the file green.

- [ ] 2.4 **Page property and Fuseki** (tester; after 2.2 and 2.3b). · D-5 · D-6 · INV-2 · INV-3 · INV-4
  - The property of INV-3 in `tests/unit/api/test_referrers_route.py`, with the steps the
    Invariants table names;
    `tests/integration/store/test_referenced_removal.py`: a refused removal of three roots on
    Fuseki carries the same `InUse`.
  - Done when: both green.

- [ ] 2.5 **Figures, budgets and close (lead).** Profile run of `test_profile_referrers.py`.
  The referrers page asserts `PAGE_MEDIAN_MS` at 10,000. `CASCADE_MEDIAN_MS` is set to the after
  median at 499 times 1.2 and asserted. `evidence/figures.md`, `CHANGELOG.md`, `make check-all`,
  `make test-containers`. · DEC-5
  - Done when: the cascade's after range lies below its before range and the page is at or under
    300 ms, or the matching error matrix row is followed.

## 3. Stage 3: the stream (#971)

- [ ] 3.1 **Re-ground, baseline and the parts (lead).** `impact` on `_keyset_query` and
  `SparqlCatalogue._summaries`. Profile run of the stream test and the page test of
  `test_catalogue_budgets.py`. Then one summary request of the 1,226 fixture sent to Fuseki in
  parts, three times each: the count, the `BEFORE` part, the page sub-select, the whole
  request. · D-7
  - Done when: the before figures and the four medians are in `evidence/figures.md`, with one
    line naming the largest share (the condition of 3.2).

- [ ] 3.2 **Two reads per page** (builder; only if 3.1 names the summary join as the largest
  share). · D-7 · INV-5 · small 40
  - Test first (unit) `tests/unit/persistence/test_catalogue.py`: a summary page asks the store
    exactly two queries; `test_a_walk_skips_a_root_deleted_between_its_reads` (the root is left
    out and `next_after` is kept); `test_a_walk_reaches_imported_roots_once`; :236-253,
    :282-305 and :349 stay green.
  - Files: `rdf_persistence/persistence/services/catalogue_queries.py`, `sparql_catalogue.py`.
  - Done when: the file green.

- [ ] 3.2b **The walk on Fuseki** (tester; after 3.2, or after 3.1 when 3.2 is not taken). · D-7 · INV-5
  - `tests/integration/store/test_catalogue.py`: `test_a_two_graph_root_is_reached_once`, a
    summary walk on Fuseki over a root with two typed aggregate graphs.
  - Done when: the test green.

- [ ] 3.3 **Re-baseline** (lead; only if 3.2 is not taken, or the median of three runs after it
  is over 1,045 ms). `STREAM_MEDIAN_MS` becomes the median of three idle runs times 1.2; one
  line in `evidence/decisions-log.md` with the figures and the reason; a comment on #971, shown
  to the owner before it is posted. · DEC-4
  - Done when: the line is written and the test green on an idle machine.

- [ ] 3.4 **Figures and close (lead; after stages 1 and 2 are merged).** Profile runs of all
  three files on an idle machine, one at a time (DEC-6); the table of the Demo in
  `evidence/figures.md`; `CHANGELOG.md`; `make check-all`, `make test-containers`; the
  acceptance report. · DEC-5 · DEC-6
  - Done when: every target of the EPIC's success measure reads met, or names its recorded
    exception (DEC-4, OQ-3).

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 and 1.4 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 and 1.8 · [ ] 1.9
- [ ] 2.1 · [ ] 2.2 and 2.3 (conditional) · [ ] 2.3b (conditional) · [ ] 2.4 · [ ] 2.5
- [ ] 3.1 · [ ] 3.2 (conditional) · [ ] 3.2b · [ ] 3.3 (conditional) · [ ] 3.4

A task's file limit of 3 counts every file it edits, tests included, generated files aside.

Stages 1, 2 and 3 may be built in parallel. They share `collaboration/services/collaboration.py`
(tasks 1.6 and 2.3, different methods) and the close files (`CHANGELOG.md`,
`evidence/figures.md`, `tests/audit/scenario-map.csv`): the second to land rebases on `develop`
before its PR. Profile runs are the lead's and run one at a time, never while another stage's
Fuseki lane runs. Stage 3 closes last: task 3.4 measures all three.

## Verification

`openspec validate listing-query-cost --strict`; per stage `make check-all` and
`make test-containers`; the three profile runs against the targets of the EPIC's success measure;
the clarity gate in `evidence/clarity-gate.md`.
