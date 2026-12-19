<!-- Parents: backlog EPIC B13 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 11, approved by the owner 2026-12-04); the archived
     catalogue-port DEC-2, DEC-5, DEC-8, DEC-10 (the Catalogue is where a search index comes; no
     hidden count); the owner's option B (analysis/p6-generate-or-configure.md, § Owner's decision;
     record-rules-and-decisions DEC-1); enforcement-in-the-core DEC-1, DEC-12 (the decision point
     and the contract for later surfaces); capabilities rp-catalogue, rp-metamodel, rp-service-api.
     Seeds: inputs/seed.md, inputs/recheck.md. -->

# EPIC: Search by the words in an aggregate's text

> **Status 2026-12-18 (portfolio review):** both stages are merged (stage 2 as #968, released in
> 0.40.0). Only the close of stage 2 (task 2.4) and the archive (task 3.1) remain: an archive
> request to `spec-stewardship`. `search-in-list-screens` builds on it.

**Golden-thread parents:** backlog EPIC **B13** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 11), answering F-P5-008 (medium), F-P4-022 (low) and F-P1A-019 (medium), and Q-22; the
archived `catalogue-port` change, whose DEC-2 made the Catalogue port the place where a search
comes "without any client changing"; `enforcement-in-the-core` DEC-1 and DEC-12, the decision
point every new read runs under; capabilities `rp-catalogue`, `rp-metamodel` and `rp-service-api`.

**Need served (D-12):** story S5 of the review ("an author searches documents by words in their
text", `analysis/p5-target.md` § S5). Today a consumer can only look up by a substring of a label
or of a slot marked for lookup, the whole text as one string.

**The answers:** the developer answered Q-22 and Q-B13-1 to Q-B13-4 on 2026-12-05, option (a)
each ([inputs/qa.md](inputs/qa.md)). Each decision cites its question as `(Q-n (a))`.

## Appetite

**MEDIUM.** One new read on an existing port, with its model mark, plan and page classes, one
query, one kit call, one route and one perf guard. No new port, adapter, dependency, container
or stored data. Two stages, one PR each.

## Why

A user who remembers a few words of a document's description cannot find it: lookup matches the
whole text as one substring of a label or a marked slot (`lookup_query.py:49-53`), so "dune
desert" finds nothing in "the desert planet of Dune" (F-P5-008). P5 asks for a search port, text
first and vector later, under the policy. P1 notes that lookup and contains filters are unindexed
scans whose cost grows with the tenant, and asks for a measurement on a large tenant before any
index (F-P1A-019). The `catalogue-port` change already made the Catalogue the one port for such
reads, so search can arrive there without a new seam, and B5 gives it the one decision point
every new surface must run under.

The brief asked to reuse the store's own text index first (P-0008). On Fuseki that is jena-text,
and it cannot be used as the toolkit runs Fuseki: tenant databases are created at run time through
the admin API, and Fuseki 5.5.0 removed the upload of the assembler a text index needs
(`inputs/recheck.md`, CVE-2025-50151). This EPIC therefore ships the operation, its contract and
its measurement on SPARQL, and leaves the index to a measured trigger (DEC-3).

## Solution outline

1. **One more Catalogue read** (DEC-2). `Catalogue.search(plan)` takes a `SearchPlan` (the words,
   the classes and slots in scope, the language, the hidden graphs, the window) and answers the
   roots that hold every word, best first, one page and whether more follow. The SPARQL Catalogue
   answers it with one query; B5's guarded catalogue adds the caller's hidden graphs, as it does
   for listings.
2. **What is searched comes from the model** (DEC-4). The lookup slots (labels and `rp_lookup`)
   plus the slots a class marks with a new annotation `rp_search: true`, read from the schema at
   start-up (data, option B); generation refuses a mark on a slot search cannot read.
3. **Words, not a substring** (DEC-3, DEC-5, DEC-8). The text is split into words; an aggregate
   matches when every word occurs, ignoring case, in one of its search slots, optionally only in
   values of one language. Hits whose labels hold every word come first; no relevance score.
4. **Under the policy, before paging** (DEC-9, DEC-10). The kit opens a checked session, plans
   with the caller's hidden graphs and readable slots, and pages a window of 1,000 hits with no
   total and no hidden count.
5. **Served and measured** (DEC-11, DEC-12). `kit.search` and `GET .../rp-search` serve it; a perf
   guard holds its median, and a one-off probe times lookup and search on a tenant ten times the
   spike's, which answers F-P1A-019 and sets the trigger for a text index.

## Key decisions

- **DEC-1** (Q-22 (a)) Text search now; vector search later, as a further Catalogue
  operation with its own plan, opened by a story that needs it. No embedding, model or vector
  store here. Rejected: both now (no story needs vectors yet, and it needs an embedding model and
  a vector store, beyond MEDIUM); text only with no word on vectors (the same work, minus the
  todo that keeps the port open for it).
- **DEC-2** Search is a Catalogue operation, `Catalogue.search(plan: SearchPlan) -> SearchHits`,
  beside `lookup`, as `catalogue-port` DEC-2 placed it ("the index finds, the store answers").
  One aggregate read by IRI stays on the store. Rejected: a second port `SearchIndex` (a second
  injection point, and an index adapter still delegates listings to the store; it reverses the
  `rp-catalogue` purpose, "a search index can later serve them without any client changing").
- **DEC-3** (Q-B13-1 (a)) The SPARQL Catalogue is the only adapter: a case-folded
  `CONTAINS` per word over the search slots, every word required. No text index in this EPIC:
  Fuseki 5.5 and later cannot create a text-indexed database at run time, and the toolkit
  creates one database per tenant at run time (`inputs/recheck.md`). An index is a later EPIC,
  opened by DEC-12's trigger. Rejected: jena-text with each tenant's assembler in
  `$FUSEKI_BASE/configuration/` (a Fuseki restart per new tenant); an external engine fed after
  each commit (search would lag the write, against the "no lag after a write" the developer set
  for the read side in `catalogue-port`, and a new container and dependency, beyond MEDIUM).
- **DEC-4** (Q-B13-2 (a)) The search slots of a class are its lookup slots (label slots
  and `rp_lookup` marks) plus the slots it marks `rp_search: true` (on the slot or its
  `slot_usage`, inherited like `rp_lookup`). Only the root's own slots are read, never an owned
  part's. The service reads them from the schema at start-up (behaviour as data, option B); the
  annotation is a generated enum value (contract). Generation refuses an `rp_search` mark on a
  slot the class's listing does not take or whose range is not a string or a language string,
  as for `rp_lookup`. Rejected: every string slot (slowest, and searches codes and internal
  text); `rp_lookup` marks only (a long description marked for lookup slows every picker).
- **DEC-5** Matching and order, with no relevance score (`catalogue-port` DEC-5 left scores to an
  engine): the text is split on white space into at most 8 distinct words; an aggregate matches
  when each word is contained, ignoring case, in some value of its search slots (not necessarily
  the same value). Order: first the hits whose label slots hold every word, then the rest; within
  each, by the lowest label value ignoring case, then by IRI. Rejected: a word-boundary match
  (SPARQL `REGEX` word classes differ between Jena and rdflib, so the fake and Fuseki would
  disagree); any word instead of every word (long texts flood the page).
- **DEC-6** Freshness: a search sees every commit that returned before it started, because it
  queries the store. This is the port's contract (`rp-catalogue`): a later adapter that lags must
  re-open this decision. Rejected: an eventual index with a stated lag (DEC-3).
- **DEC-7** Tenant isolation: one search reads one tenant's database through that tenant's
  registry; never across tenants (`catalogue-port` no-go kept).
- **DEC-8** (Q-B13-3 (a)) Multilingual text: an optional `lang` (one BCP 47 tag) limits
  the words to values tagged with that language or a sub-tag of it (`en` takes `en-GB`) and to
  untagged values; without it every language is searched. No stemming, stop words or accent
  folding; case folding is SPARQL's `LCASE`. Rejected: an analyser per language (an engine's job,
  later); no language parameter (a bilingual vocabulary answers each word in either language).
- **DEC-9** Access follows B5's contract (`enforcement-in-the-core` DEC-12): the kit opens the
  caller's checked session as `kit.caller_session(caller, tenant, Action.READ)` does (its two
  calls, `gate.tenant_access` then `checked_session`, made by the kit because the service needs
  the access; design D-6); the plan's hidden graphs are
  `policy.visible_graphs(caller, access).hidden` and its slots those `policy.readable_slots`
  allows, so a caller cannot find an aggregate by text it may not read; B5's `GuardedCatalogue`
  adds `guard.hidden()` to a search plan as it does to a listing. Filtering happens in the query,
  before order and window. No total, no hidden count (`catalogue-port` DEC-8). Rejected: filtering
  hits after the query (pages short of their limit, and a count of what was cut leaks).
- **DEC-10** Paging: `limit` 1 to 200 (default 20), `offset` from 0, with `offset + limit` at most
  1,000; the page carries `next_offset` when another hit follows (the query asks `limit + 1`).
  Rejected: a total (a second scan, and a probe of hidden words through counts); a keyset cursor
  (the order changes as labels change; a search page is read by a person, not walked).
- **DEC-11** (Q-B13-4 (a)) Surfaces: `kit.search` (on `ServiceKit` beside `kit.lookup`; B6 moves
  both, design DD-1) is the contract
  B8 and B9 call, and REST serves `GET /{tenant_segment}/{t}/rp-search`, JSON only, answering a
  `SearchPage` of the `LookupItem`s lookup answers. An MCP `search` tool is a todo. Rejected: an
  MCP tool now (B8's tool set is the developer's, R-0021).
- **DEC-12** F-P1A-019 is measured, not fixed: a perf guard holds search's median on the 1,226
  fixture, and a one-off probe times lookup and search on 1,226 and 12,260 aggregates, recorded in
  `evidence/`. Trigger for the text-index EPIC: a search or lookup median over 1 s on 12,260
  aggregates; the probe's verdict goes to the developer. Rejected: no measurement (the finding's
  own recommendation); an index first (no number says it is needed).
- **DEC-13** (leader's choice) No separate in-memory search fake: the SPARQL Catalogue over the
  testkit's in-memory `FakeStore` is the in-memory path, and a testkit conformance function runs
  any Catalogue's `search` against the scenarios, on the fake and on Fuseki, so a later index
  adapter proves itself the same way. Rejected: a Python fake (a second matcher to keep equal).

The PLAN holds the anti-patterns ([design.md#anti-patterns](design.md#anti-patterns)), the error
matrix ([design.md#error-matrix](design.md#error-matrix)) and the test cases (`tasks.md`, TC tables).

## Rabbit-holes

- **A text index on Fuseki** (DEC-3): out until DEC-12's trigger fires; then its own EPIC chooses
  between jena-text with configured databases, another store's index and an external engine.
- **Ranking.** Two groups and label order (DEC-5); relevance scores, highlighting, typo tolerance
  and facets are an engine's.
- **Word boundaries and accents.** Engines disagree (DEC-5, DEC-8); contains and `LCASE` only.
- **Owned parts' text** (a chapter's body). Root slots only (DEC-4); a todo if a story needs it.
- **Query cost of many words.** At most 8 words, each one `FILTER EXISTS`; the probe measures it.

## No-gos

- No new port, adapter, container or dependency; no text or vector index (DEC-1, DEC-2, DEC-3).
- No change to lookup, its route, its order or its answers; no change to listings.
- No search across tenants (DEC-7); no total or hidden count (DEC-9, DEC-10).
- No stemming, stop words, accent folding, Unicode normalisation (NFC against NFD) or relevance
  score (DEC-5, DEC-8).
- No search of owned parts or file contents (DEC-4).
- No MCP tool and no change to B8's or B9's code (DEC-11).
- No consumer terms in package code, tests or pages.

## Dependencies and position

Eleventh in the backlog's order ("B12, B13, B14 as capacity allows"). Merged on `develop` before
stage 1: B4 (`split-the-session`: `SessionScope`, the injectable `Catalogue`; merged) and B5
(`enforcement-in-the-core`: `AccessPolicy.visible_graphs`, `readable_slots`, `GuardedCatalogue`,
`kit.caller_session`; stages 1 and 2 merged, stage 3 before search starts). B6
(`split-the-api-kit`) is no longer a prerequisite (revised 2026-12-06, design DD-1): search lands
in today's `kit.py` and `catalogue_routes.py` beside lookup, and B6 moves both when it runs. B8
and B9 need nothing from this EPIC; each may call `kit.search` later. B17 carries the how-to into
the client-side docs.

---

## What Changes

- `rdf_persistence/model/rp_core.yaml`: `RpAnnotation` gains `rp_search`.
- `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`: new `SearchPlan`,
  `SearchHits` and their slots; `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`: new
  `SearchPage`. Generated code follows (`make generate`).
- `rdf_persistence_generation/checks/hard.py`: `_mark_problems` checks `rp_search`.
- `schema/services/served_structure.py`: `search_slots(view, cls)`.
- `persistence/services/catalogue.py`: `Catalogue.search`; new `persistence/services/search_query.py`;
  `SparqlCatalogue.search`; B5's `GuardedCatalogue.search` (`scope_guard.py`).
- New `api/services/search.py` (`Searches`); `ServiceKit.search` in `kit.py`; `add_search_route`
  beside `add_lookup_route` in `catalogue_routes.py`, with its OpenAPI text.
- New `rdf_persistence/testkit/search_conformance.py`.
- Tests: unit, feature (`tests/feature/catalogue_search.feature`), integration on Fuseki, perf.
- Docs: `howto/summaries-lookup-and-streams.adoc` (a search section),
  `reference/http-api.adoc`, `architecture/generation.adoc` (the mark), `questions.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-catalogue`: MODIFIED "Reads that find aggregates go through the Catalogue"; ADDED "Search
  finds aggregates by the words in their text", "Search leaves out what the caller may not read",
  "Search meets its budget".
- `rp-metamodel`: ADDED "A class marks its search slots".
- `rp-service-api`: ADDED "The router serves a search across types".

## Impact

`rdf_persistence/model/rp_core.yaml`, `model/technical/persistence/rp_persistence_services.yaml`,
`model/technical/api/rp_api_entrypoints.yaml` and their generated code;
`rdf_persistence_generation/checks/hard.py`; `schema/services/served_structure.py`;
`persistence/services/catalogue.py`, `sparql_catalogue.py`, `search_query.py` (new),
`scope_guard.py`; `api/services/search.py` (new); `api/entrypoints/kit.py`, `catalogue_routes.py`,
`router.py`, `openapi.py`, `catalogue_openapi.py`; `rdf_persistence/testkit/search_conformance.py` (new);
`tests/fixtures/library/books.yaml` (one mark); new tests in `tests/unit/`, `tests/feature/`,
`tests/integration/store/`, `tests/perf/store/`; `tests/audit/scenario-map.csv`; the docs above;
`CHANGELOG.md`. The first consumer: nothing changes until it marks slots `rp_search` and calls
the route.
